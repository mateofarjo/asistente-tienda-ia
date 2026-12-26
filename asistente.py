"""Asistente de compras con IA para una tienda de ropa (demo).

Agente con tool use escrito a mano sobre la API de Google Gemini.
Usa datos de PRUEBA inventados (data/productos_prueba.json).

Uso:
    python asistente.py      # corre 3 consultas de ejemplo en la consola
"""

import json
import time
from pathlib import Path

from dotenv import load_dotenv
from google import genai
from google.genai import errors, types
from pydantic import BaseModel, Field

RAIZ = Path(__file__).resolve().parent
load_dotenv(RAIZ / ".env")   # lee GEMINI_API_KEY
# timeout: si Gemini no contesta en 40 s, cortamos esa espera.
# attempts=1: sin reintentos escondidos de la librería; los hacemos nosotros y los ves en pantalla.
client = genai.Client(http_options=types.HttpOptions(
    timeout=40_000, retry_options=types.HttpRetryOptions(attempts=1)))
MODELO = "gemini-3.1-flash-lite"   # modelo principal; si se satura, se prueba otro


# Si Google dice 503 (modelo saturado), reintentamos y, si sigue,
# pasamos a otro modelo "flash" disponible en la cuenta (suelen estar menos cargados).
def modelos_de_respaldo():
    nombres = []
    for m in client.models.list():
        nombre = m.name.replace("models/", "")
        acciones = getattr(m, "supported_actions", None) or []
        if "flash" in nombre and "generateContent" in acciones and nombre != MODELO \
                and not any(x in nombre for x in ("image", "tts", "audio", "live")):
            nombres.append(nombre)
    return nombres


def generar(**kwargs):
    global MODELO
    kwargs.pop("model", None)
    modelos = [MODELO]
    respaldo_cargado = False
    i = 0
    while i < len(modelos):
        for intento in range(3):
            try:
                r = client.models.generate_content(model=modelos[i], **kwargs)
                MODELO = modelos[i]   # nos quedamos con el que anduvo para las próximas llamadas
                return r
            except errors.ClientError as e:
                # 404 o 429: ese modelo no existe o se terminó su cupo gratis del día
                print(f"  [{modelos[i]} no disponible ({e.code}), lo salteo]")
                break
            except Exception as e:  # 503 o se tardó demasiado
                espera = 3 * (intento + 1)
                print(f"  [{modelos[i]} no responde ({getattr(e, 'code', 'tardó demasiado')}), reintento en {espera} s]")
                time.sleep(espera)
        if not respaldo_cargado:
            modelos += modelos_de_respaldo()
            respaldo_cargado = True
        i += 1
        if i < len(modelos):
            print(f"  [pruebo con otro modelo: {modelos[i]}]")
    raise RuntimeError("Todos los modelos gratis están saturados. Probá en un rato.")

# Catálogo de prueba (inventado).
PRODUCTOS = json.loads((RAIZ / "data" / "productos_prueba.json").read_text(encoding="utf-8"))


# ───────────── 1) Las herramientas: funciones comunes de Python ─────────────
# Solo LEEN datos. Nunca crean pedidos ni tocan stock.

def buscar_productos(texto=None, categoria=None, precio_max=None, solo_sale=False):
    resultados = []
    for p in PRODUCTOS:
        if texto and texto.lower() not in p["nombre"].lower():
            continue
        if categoria and categoria.lower() != p["categoria"].lower():
            continue
        if precio_max is not None and p["precio"] > precio_max:
            continue
        if solo_sale and not p["en_sale"]:
            continue
        # Devolvemos solo lo necesario: menos datos = menos tokens = más barato.
        resultados.append({"slug": p["slug"], "nombre": p["nombre"], "precio": p["precio"], "en_sale": p["en_sale"]})
    return resultados or "No hay productos que coincidan"


def ver_talles_y_stock(slug):
    for p in PRODUCTOS:
        if p["slug"] == slug:
            return {"nombre": p["nombre"], "variantes": p["variantes"]}
    return "No existe un producto con ese slug"


# Costo y demora de envío. Datos INVENTADOS para la demo.
ENVIOS = {
    "buenos aires": {"costo": 6500, "demora": "2 a 3 días hábiles"},
    "cordoba": {"costo": 8500, "demora": "3 a 5 días hábiles"},
    "rosario": {"costo": 7500, "demora": "3 a 4 días hábiles"},
    "mendoza": {"costo": 9500, "demora": "4 a 6 días hábiles"},
}
OTRA_CIUDAD = {"costo": 11000, "demora": "5 a 7 días hábiles"}


def consultar_envio(ciudad):
    clave = ciudad.lower().replace("ó", "o").strip()
    datos = ENVIOS.get(clave, OTRA_CIUDAD)
    return {"ciudad": ciudad, **datos}


# Diccionario para encontrar la función por su nombre.
FUNCIONES = {"buscar_productos": buscar_productos, "ver_talles_y_stock": ver_talles_y_stock,
             "consultar_envio": consultar_envio}


# ───────────── 2) La descripción que lee el modelo ─────────────
herramientas = [
    {
        "name": "buscar_productos",
        "description": "Busca prendas en el catálogo de la tienda. Usala antes de recomendar cualquier producto. Todos los filtros son opcionales.",
        "parameters": {
            "type": "object",
            "properties": {
                "texto": {"type": "string", "description": "Palabra del nombre, por ejemplo 'jean' o 'vestido'"},
                "categoria": {"type": "string", "description": "Vestidos, Jeans, Remeras, Tops o Abrigos"},
                "precio_max": {"type": "integer", "description": "Precio máximo en pesos"},
                "solo_sale": {"type": "boolean", "description": "True para traer solo productos en sale"},
            },
        },
    },
    {
        "name": "ver_talles_y_stock",
        "description": "Devuelve los talles, colores y stock de un producto. Usala cuando pregunten si hay un talle.",
        "parameters": {
            "type": "object",
            "properties": {"slug": {"type": "string", "description": "El slug que devolvió buscar_productos"}},
            "required": ["slug"],
        },
    },
    {
        "name": "consultar_envio",
        "description": "Devuelve el costo y la demora del envío a una ciudad de Argentina. Usala cuando pregunten por envíos.",
        "parameters": {
            "type": "object",
            "properties": {"ciudad": {"type": "string", "description": "Ciudad de destino, por ejemplo 'Mendoza'"}},
            "required": ["ciudad"],
        },
    },
]

config = types.GenerateContentConfig(
    system_instruction=(
        "Sos el asistente de compras de una tienda de ropa. Respondé corto y amable, en español rioplatense. "
        "Nunca inventes productos, precios, stock ni costos de envío: usá siempre las herramientas. "
        "Si no podés ayudar (cambios, reclamos, pagos), decí que la atiende una persona por WhatsApp."
    ),
    tools=[types.Tool(function_declarations=herramientas)],
    automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True),  # el loop lo hacemos nosotros
)


# ───────────── 3) El loop de tool use ─────────────
def preguntar(pregunta):
    contents = [types.Content(role="user", parts=[types.Part(text=pregunta)])]

    for vuelta in range(5):                                   # freno: máximo 5 vueltas
        respuesta = generar(model=MODELO, contents=contents, config=config)

        if not respuesta.function_calls:                      # no pidió herramientas: terminó
            return respuesta.text

        contents.append(respuesta.candidates[0].content)      # guardamos su pedido
        partes = []
        for llamada in respuesta.function_calls:
            resultado = FUNCIONES[llamada.name](**(llamada.args or {}))
            print(f"  [herramienta] {llamada.name}({llamada.args}) -> {resultado}")
            partes.append(types.Part.from_function_response(name=llamada.name, response={"result": resultado}))
        contents.append(types.Content(role="user", parts=partes))  # le devolvemos los resultados

    return "Corté: demasiadas vueltas"


# ───────────── 4) Extra: la respuesta final con formato fijo ─────────────
# Convertimos la respuesta en un JSON validado que una tienda online
# podría mostrar (texto + productos sugeridos + botón de WhatsApp).
class RespuestaAsistente(BaseModel):
    respuesta: str = Field(description="El texto para mostrarle a la clienta")
    productos_sugeridos: list[str] = Field(description="Slugs de los productos nombrados")
    necesita_humano: bool = Field(description="True si hay que derivar a WhatsApp")


def estructurar(texto):
    r = generar(
        model=MODELO,
        contents=f"Pasá esta respuesta de un asistente de tienda al formato pedido:\n\n{texto}",
        config={"response_mime_type": "application/json",
                "response_json_schema": RespuestaAsistente.model_json_schema()},
    )
    return RespuestaAsistente.model_validate_json(r.text)


if __name__ == "__main__":
    preguntas = [
        "¿Tenés el vestido de lino negro en talle M?",
        "¿Qué jeans tienen en sale por menos de 50 mil?",
        "Quiero cambiar una remera que compré la semana pasada",
    ]
    for p in preguntas:
        print(f"\nClienta: {p}")
        texto = preguntar(p)
        print(f"Asistente: {texto}")
        print("Como JSON:", estructurar(texto).model_dump())

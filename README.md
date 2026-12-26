# Asistente de compras con IA para una tienda de ropa

🇬🇧 [English version](README.en.md)

Demo de un agente que atiende las consultas de clientes de una tienda online: busca prendas, revisa talles y stock, calcula envíos y deriva a una persona lo que no puede resolver (cambios, reclamos, pagos).

> Los productos, el stock y los costos de envío son **datos de prueba inventados**. No hay ninguna tienda real conectada.

<!-- Demo: cuando esté grabado, guardá el GIF en docs/demo.gif y sacá los comentarios de la línea de abajo.
![Demo del asistente](docs/demo.gif)
-->

## Qué muestra este proyecto

- **Tool use (function calling) escrito a mano:** el modelo decide qué herramienta usar y con qué parámetros; el loop que ejecuta las herramientas y le devuelve los resultados está programado a mano, sin llamadas automáticas.
- **3 herramientas de solo lectura:** `buscar_productos`, `ver_talles_y_stock` y `consultar_envio`. El modelo puede combinar varias para responder una sola pregunta.
- **Memoria de la conversación:** en el chat web se manda el historial completo en cada turno.
- **Salida estructurada:** la respuesta final se convierte a JSON validado con Pydantic (texto, productos sugeridos y si hace falta una persona).
- **Robustez:** timeout, reintentos visibles y cambio automático a otro modelo si el principal está saturado (error 503) o sin cupo.
- **Interfaz web** con Gradio.

## Cómo funciona el loop de tool use

```
Cliente: "¿Tenés el vestido de lino negro en talle M?"
   │
   ▼
1. Se manda la pregunta + la descripción de las herramientas a Gemini
   │
   ▼
2. Gemini responde: "llamá a buscar_productos(texto='vestido de lino')"
   │
   ▼
3. El código ejecuta la función en Python y le devuelve el resultado
   │
   ▼
4. Gemini pide otra: "llamá a ver_talles_y_stock(slug='vestido-lino-negro')"
   │
   ▼
5. Con los datos reales, Gemini escribe la respuesta final
   "Ese vestido no tiene stock en M, pero hay en S y L."
```

El loop se repite hasta que el modelo deja de pedir herramientas, con un freno de 5 vueltas para que nunca quede girando.

## Estructura

```
asistente-tienda-ia/
├── asistente.py             # herramientas, loop de tool use, reintentos y salida estructurada
├── chat_web.py              # chat web con Gradio (usa asistente.py)
├── data/
│   └── productos_prueba.json  # catálogo inventado
├── docs/                    # capturas y demo.gif
├── requirements.txt
└── .env.example             # copialo a .env y poné tu clave
```

## Cómo correrlo

Necesitás Python 3.10 o más nuevo y una clave gratis de [Google AI Studio](https://aistudio.google.com/apikey).

**Con pip:**

```bash
python -m venv .venv
source .venv/bin/activate        # en Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env             # en Windows: copy .env.example .env
# abrí .env y pegá tu clave en GEMINI_API_KEY
python chat_web.py               # abre http://127.0.0.1:7860
```

**Con uv:**

```bash
cp .env.example .env             # y pegá tu clave
uv run --with-requirements requirements.txt chat_web.py
```

Para ver 3 consultas de ejemplo en la consola, con el JSON de cada respuesta:

```bash
python asistente.py
# o: uv run --with-requirements requirements.txt asistente.py
```

## Ejemplos para probar

| Pregunta | Qué hace el asistente |
|---|---|
| "¿Tenés el vestido de lino negro en talle M?" | Busca el producto, revisa el stock y avisa que en M no hay. |
| "Quiero la bermuda gris talle 38, ¿llega a Córdoba?" | Combina dos herramientas: stock y envío. |
| "¿Qué jeans tienen en sale por menos de 50 mil?" | Filtra por categoría, precio y sale. |
| "Quiero devolver algo que compré" | No lo resuelve solo: deriva a una persona por WhatsApp. |

## Stack

Python · Google Gemini API (`google-genai`) · Pydantic · Gradio · python-dotenv

## Seguridad

- La clave va en `.env`, que está en `.gitignore` y nunca se sube al repo.
- Las herramientas solo leen datos: no crean pedidos ni modifican stock.

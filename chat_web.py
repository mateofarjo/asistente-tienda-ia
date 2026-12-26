"""Chat web local para el asistente (Gradio).

Datos de prueba inventados. Mantiene el historial de la charla.

Uso:
    python chat_web.py       # abre http://127.0.0.1:7860
"""

import gradio as gr
from google.genai import types

import asistente as base   # herramientas, modelo y reintentos


def responder(mensaje, historial_web):
    # Gradio nos da la charla anterior como lista de {"role", "content"}.
    # La pasamos al formato de Gemini (el asistente en Gemini se llama "model").
    contents = []
    for m in historial_web:
        if isinstance(m, dict):                      # formato nuevo de Gradio
            pares = [(m["role"], m["content"])]
        else:                                        # formato viejo: (usuario, asistente)
            pares = [("user", m[0]), ("assistant", m[1])]
        for rol, texto in pares:
            if isinstance(texto, list):              # Gradio 6 puede mandar partes: [{"type": "text", "text": ...}]
                texto = " ".join(p.get("text", "") for p in texto if isinstance(p, dict))
            if texto:
                rol = "user" if rol == "user" else "model"
                contents.append(types.Content(role=rol, parts=[types.Part(text=str(texto))]))
    contents.append(types.Content(role="user", parts=[types.Part(text=mensaje)]))

    for vuelta in range(5):                                  # mismo loop de tool use que asistente.py
        r = base.generar(model=base.MODELO, contents=contents, config=base.config)
        contents.append(r.candidates[0].content)
        if not r.function_calls:
            return r.text
        partes = []
        for llamada in r.function_calls:
            resultado = base.FUNCIONES[llamada.name](**(llamada.args or {}))
            print(f"  [herramienta] {llamada.name}({llamada.args})")   # lo ves en la consola
            partes.append(types.Part.from_function_response(name=llamada.name, response={"result": resultado}))
        contents.append(types.Content(role="user", parts=partes))
    return "Perdón, no pude resolverlo. Escribinos por WhatsApp."


opciones = dict(
    title="Asistente de compras con IA (demo)",
    description="Datos de prueba. Preguntá por prendas, talles o envíos.",
    examples=["¿Tenés jeans en sale?", "¿Hay vestido de lino en talle L?", "¿Cuánto sale el envío a Córdoba?"],
)
try:
    app = gr.ChatInterface(responder, type="messages", **opciones)
except TypeError:            # Gradio 6 ya no usa "type"
    app = gr.ChatInterface(responder, **opciones)

print("Abrí en el navegador: http://127.0.0.1:7860  (dejá esta ventana abierta)")
app.launch(inbrowser=True)   # abre el navegador solo; queda solo en tu compu

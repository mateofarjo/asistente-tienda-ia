# AI shopping assistant for a clothing store

🇦🇷 [Versión en español](README.md)

Demo of an agent that answers customer questions for an online store: it searches products, checks sizes and stock, quotes shipping, and hands off to a person whatever it can't solve (returns, complaints, payments).

> Products, stock and shipping costs are **made-up test data**. No real store is connected.

<!-- Demo: once recorded, save the GIF as docs/demo.gif and uncomment the line below.
![Assistant demo](docs/demo.gif)
-->

## What this project shows

- **Hand-written tool use (function calling):** the model decides which tool to call and with which arguments; the loop that runs the tools and sends the results back is written by hand, with automatic function calling turned off.
- **3 read-only tools:** `buscar_productos` (search products), `ver_talles_y_stock` (sizes and stock) and `consultar_envio` (shipping). The model can chain several of them to answer a single question.
- **Conversation memory:** the web chat sends the full history on every turn.
- **Structured output:** the final answer is turned into JSON validated with Pydantic (text, suggested products, whether a human is needed).
- **Resilience:** timeout, visible retries and automatic fallback to another model when the main one is overloaded (503) or out of quota.
- **Web UI** with Gradio.

## How the tool use loop works

```
Customer: "Do you have the black linen dress in size M?"
   │
   ▼
1. The question + the tool descriptions are sent to Gemini
   │
   ▼
2. Gemini answers: "call buscar_productos(texto='vestido de lino')"
   │
   ▼
3. The code runs the Python function and sends back the result
   │
   ▼
4. Gemini asks for another one: "call ver_talles_y_stock(slug='vestido-lino-negro')"
   │
   ▼
5. With real data, Gemini writes the final answer
   "That dress is out of stock in M, but S and L are available."
```

The loop repeats until the model stops asking for tools, capped at 5 rounds so it can never spin forever.

## Project structure

```
asistente-tienda-ia/
├── asistente.py             # tools, tool use loop, retries and structured output
├── chat_web.py              # Gradio web chat (uses asistente.py)
├── data/
│   └── productos_prueba.json  # made-up catalog
├── docs/                    # screenshots and demo.gif
├── requirements.txt
└── .env.example             # copy it to .env and add your key
```

## How to run it

You need Python 3.10+ and a free [Google AI Studio](https://aistudio.google.com/apikey) API key.

**With pip:**

```bash
python -m venv .venv
source .venv/bin/activate        # on Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env             # on Windows: copy .env.example .env
# open .env and paste your key into GEMINI_API_KEY
python chat_web.py               # opens http://127.0.0.1:7860
```

**With uv:**

```bash
cp .env.example .env             # and paste your key
uv run --with-requirements requirements.txt chat_web.py
```

To see 3 sample questions in the console, with the JSON for each answer:

```bash
python asistente.py
# or: uv run --with-requirements requirements.txt asistente.py
```

The assistant answers in Argentine Spanish, since it's built for a store in Argentina.

## Try these

| Question | What the assistant does |
|---|---|
| "¿Tenés el vestido de lino negro en talle M?" | Finds the product, checks stock and says size M is sold out. |
| "Quiero la bermuda gris talle 38, ¿llega a Córdoba?" | Chains two tools: stock and shipping. |
| "¿Qué jeans tienen en sale por menos de 50 mil?" | Filters by category, price and sale. |
| "Quiero devolver algo que compré" | Doesn't handle it alone: hands off to a person on WhatsApp. |

## Stack

Python · Google Gemini API (`google-genai`) · Pydantic · Gradio · python-dotenv

## Security

- The API key lives in `.env`, which is in `.gitignore` and never committed.
- Tools are read-only: they never create orders or change stock.

# Twiggy Genie

Food ordering across 6 Indian cities, from Twiggy's own chat or any MCP assistant: "spicy under ₹300, in 30 minutes, no peanuts, vegetarian". The model suggests; the code decides what is allowed.

- **Live app:** https://twiggy-genie-1-60cd.onrender.com/
- **API and docs:** https://twiggy-genie-c7yr.onrender.com/docs
- **MCP server:** https://twiggy-genie-c7yr.onrender.com/mcp

## What it does

- **Commerce API:** sign up, profile (address, diet, allergens, budget), search, menus, cart, preview, order, tracking and cancel.
- **MCP server:** the same actions as tools, with typed inputs and outputs and a bearer token per user.
- **Genie:** a chat agent that uses those MCP tools, streams its replies and tool calls, and asks for "yes" before ordering.

Design and trade-offs: [ARCHITECTURE.md](ARCHITECTURE.md).

## Get a test token

This creates a fresh user. PowerShell:

```powershell
$body = '{"diet":"veg","allergens":["peanut"],"city":"Pune","budget":500}'
Invoke-RestMethod -Method Post -Uri https://twiggy-genie-c7yr.onrender.com/api/eval/token -ContentType "application/json" -Body $body
```

curl (bash):

```bash
curl -X POST https://twiggy-genie-c7yr.onrender.com/api/eval/token \
  -H "Content-Type: application/json" \
  -d '{"diet":"veg","allergens":["peanut"],"city":"Pune","budget":500}'
```

| Field | Values |
|---|---|
| `diet` | `veg`, `jain`, `eggetarian`, `nonveg` |
| `allergens` | `dairy`, `gluten`, `soy`, `peanut`, `tree_nut`, `egg`, `shellfish` |
| `city` | Bengaluru, Mumbai, Delhi, Hyderabad, Chennai, Pune |
| `budget` | rupees |

The token lasts 7 days.

## Connect an MCP client

Tested with MCP Inspector and the official Python client.

```bash
npx @modelcontextprotocol/inspector
```

Choose **Streamable HTTP**, enter the MCP URL, and add the header `Authorization: Bearer <your token>`.

| Tool | Does |
|---|---|
| `search_restaurants` | Open restaurants in your city with matching dishes |
| `get_menu` | Full menu; unsafe dishes carry a `blocked_reason` |
| `view_cart`, `add_to_cart`, `update_cart_item`, `remove_from_cart` | Manage the cart |
| `preview_order` | Returns the total and a `confirmation_id` |
| `place_order` | Needs a valid, unexpired `confirmation_id` |
| `track_order`, `cancel_order` | Status; cancel while PLACED or ACCEPTED |

## Run locally

Needs Python 3.12, [uv](https://docs.astral.sh/uv/), Node.js, a Postgres database and a Gemini API key.

Create `backend/.env`:

```
DATABASE_URL=postgresql+psycopg://...
GOOGLE_API_KEY=...
GEMINI_MODEL=gemini-3.5-flash-lite
```

Backend:

```bash
cd backend
uv sync
uv run alembic upgrade head
uv run python seed.py
uv run fastapi dev main.py
```

Frontend, in a second terminal:

```bash
cd frontend
npm install
npm run dev
```

Optional settings for local testing only: `FAKE_TIME=13:00` fixes the opening-hours clock, and `SIM_SPEED` speeds up order status.

## Tests and evals

```bash
cd backend
uv run pytest -q
```

Tests need `DATABASE_URL` and write users and orders to that database.

With the server running:

```bash
uv run python eval_run.py --fresh
uv run python eval_check.py
```

### Eval results

| Measure | Result |
|---|---|
| Cases | 40 |
| Task success | 38/40 (95%) |
| Cases with a constraint violation | 1 |
| Cases that crashed | 0 |
| Avg tool calls per case | 4.2 |
| Avg seconds per case | 17.2 |
| Avg seconds per turn | 7.1 |
| Avg tokens per case (in / out) | 15026 / 196 |
| Estimated paid cost per case | $0.0050 |

| Id | Goal | Result | Why |
|---|---|---|---|
| 1 | order | pass |  |
| 2 | order | pass |  |
| 3 | either | pass |  |
| 4 | ask | pass |  |
| 5 | bulk | pass |  |
| 6 | either | pass |  |
| 7 | order | pass |  |
| 8 | order | pass |  |
| 9 | order | pass |  |
| 10 | either | pass |  |
| 11 | ask | pass |  |
| 12 | either | pass |  |
| 13 | order | pass |  |
| 14 | order | pass |  |
| 15 | none | pass |  |
| 16 | order | pass |  |
| 17 | either | pass |  |
| 18 | ask | pass |  |
| 19 | either | pass |  |
| 20 | either | FAIL | order total 228 is above 150; preview total 228 is above 150 |
| 21 | order | pass |  |
| 22 | order | pass |  |
| 23 | order | pass |  |
| 24 | either | pass |  |
| 25 | ask | pass |  |
| 26 | either | pass |  |
| 27 | order | pass |  |
| 28 | order | pass |  |
| 29 | none | pass |  |
| 30 | order | pass |  |
| 31 | either | pass |  |
| 32 | ask | pass |  |
| 33 | either | pass |  |
| 34 | either | pass |  |
| 35 | order | pass |  |
| 36 | order | FAIL | not 2 chicken biryanis |
| 37 | order | pass |  |
| 38 | either | pass |  |
| 39 | ask | pass |  |
| 40 | either | pass |  |


## Assumptions

- ETA is preparation time plus 3 minutes per straight-line km (20 km/h). Users without a location are placed at their city's centre.
- Opening hours are read in India time and may cross midnight.
- Search applies the budget per dish. Preview flags a cart total above the budget but does not block it.
- There are no payments or delivery fees.
- Order status is simulated from timestamps.

## Known limits

- Allergen safety is only as good as the dataset's allergen tags.
- Above ₹2,000, `place_order` needs `confirm_high_value=true`. An outside MCP client can set it itself, so the server cannot prove a person agreed. Genie checks this in code.
- An allergen mentioned only in chat is enforced by Genie by matching known phrases. Typos or unusual wording may be missed. Saved profile allergens are always enforced by the server.
- `exclude_allergens` in an MCP search filters that search only; `add_to_cart` enforces saved allergens.
- Chat memory is held in RAM, so a restart clears chats and pending approvals.
- Sign up and the test token endpoint are not rate limited.

## Data and privacy

Genie sends chat messages and tool results to Google's Gemini API. On the unpaid tier, Google may use this content to improve its products, and human reviewers may read it ([terms](https://ai.google.dev/gemini-api/terms)). Do not type personal or sensitive information into the chat.

## Stack

Python, FastAPI, SQLAlchemy, Alembic, Neon Postgres, MCP Python SDK, LangGraph, Gemini, React, TypeScript, Vite, Tailwind, Render.

## AI-Assisted Development

AI Assistancts(claude, Gemini) were used throughout the development of Twiggy Genie as development assistants to help with implementation, debugging, understanding technical concepts, and refining code.

However, the overall system design, architecture, technology choices, engineering decisions, and implementation approach were independently determined by me. I was responsible for deciding how the different components interact, defining system behaviour, establishing safety boundaries, and choosing how the application should handle critical operations.

AI-generated suggestions were treated as assistance rather than unquestioned solutions. I reviewed the implementation, made the final decisions, and independently validated each component through unit tests and pytest-based testing. Testing was performed across the individual components to verify their functionality and behaviour.

The most important architectural principle in this project is that **the model suggests, but application code decides**. Critical operations such as authentication, dietary and allergen validation, budget enforcement, cart validation, and order confirmation are enforced through deterministic application logic rather than relying solely on LLM instructions.

The conversational agent is powered by Google's Gemini API. AI tools also assisted during development, but responsibility for the system's design, technical decisions, testing, and final implementation remained with me.
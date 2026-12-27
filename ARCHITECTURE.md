# Architecture

## Overview

```mermaid
flowchart LR
    U[User] --> W[React web app]
    A[Outside MCP assistant] -->|token| M[/MCP server/]
    W -->|REST| R[REST routes]
    W -->|POST /chat, streamed| G[Genie agent]
    G -->|same token| M
    G <--> L[Gemini]
    R --> S[Service layer]
    M --> S
    S --> D[(Postgres)]
```

The REST API, MCP server and Genie run in one backend app. REST and MCP call the same functions in `services.py`, so a rule written once applies to both. Genie has no private path to the database: it calls the app's own `/mcp` with the user's token, like any other client.

| Part | File | Job |
|---|---|---|
| Services | `services.py` | Search, cart, preview, order, status |
| MCP | `mcp_server.py` | Typed tools and token check |
| Agent | `genie.py` | LangGraph loop: model, tools, model |
| Guardrails | `guardrails.py` | Chat-level rules in code |
| Data | `models.py` | SQLAlchemy tables |

## Trust boundary

The model reads user text and restaurant data, so it can be wrong or be tricked. It can only request a tool call. Code decides whether the call is allowed.

| Rule | Enforced in |
|---|---|
| Saved allergens and diet | Services: search, menu, add, preview, order |
| Allergens or diet said in chat | Genie guardrails: search filters, menu marks, add and preview blocked |
| Open restaurant, own city | Services: search, add, preview, order |
| One restaurant per cart, at most 20 of a dish | Services |
| No order without a preview | Services: confirmation id |
| Second confirmation above ₹2,000 | Services flag; Genie requires a second "yes" |
| Hidden instructions in restaurant text | Descriptions are never returned by search or menu |

A dish Genie has not seen in a search or menu counts as unsafe when chat limits apply.

## Placing an order

1. `preview_order` checks the cart and stores a confirmation: the user, items, total and a 10 minute expiry.
2. `place_order` accepts it only if it belongs to the user, has not expired, the cart still matches, the large-order flag is set where needed, and every dish is still allowed.
3. The user row is locked and the confirmation id is unique on orders, so a double click or retry returns the same order.

**Why the confirmation id lives in code:** a prompt such as "always ask first" is a request the model may ignore. A stored id that the server checks cannot be skipped or invented.

The id proves that a preview happened, not that a person agreed. In Genie, code adds that: the message right after the preview must be an exact "yes" phrase. "Yes, but..." does not count, and any cart change cancels the pending approval.

## Ask or act

Genie acts when the request is enough to search, and states its assumptions. It asks one short question when it cannot tell which item is meant, or has nothing to search with. This is guided by the system prompt, not enforced in code, so the evals measure it.

## Data

Tables: `restaurants`, `dishes`, `users`, `auth_tokens`, `cart_items`, `confirmations`, `orders`.

- Passwords are hashed with Argon2. Tokens are random, stored as SHA-256 hashes and expire after 7 days.
- Confirmations and orders keep a copy of items and prices, so they show what the user approved.
- Order status (PLACED, ACCEPTED, PREPARING, OUT_FOR_DELIVERY, DELIVERED) is computed from timestamps. No background worker is needed, and a restart loses nothing.

## Choices and trade-offs

| Choice | Gain | Cost |
|---|---|---|
| One app, not microservices | Simple to deploy and reason about | Parts cannot scale separately |
| Stateless MCP | A restart loses no sessions | Each request checks the token again |
| Chat memory in RAM | No extra storage | Restart clears chats; only one server instance works |
| Order status from timestamps | No worker or queue | Simulation only; the app polls every 5 s |
| Allergens as a Postgres array | Simple overlap filter | Tied to Postgres |
| Official MCP client, not an adapter | Works with MCP SDK 2 | Tool wiring is written by hand |

## Failures and limits

- **Model unavailable:** the eval runner retries a case. Live chat has no backup model.
- **Rate limits:** chat is limited to 10 a minute per user and 30 in total; login to 5 a minute per email.
- **Scaling further:** move chat memory and rate limits to shared storage before adding a second instance.
- **Outside MCP clients:** a confirmation link that a person clicks would give real proof of consent. It is not built.
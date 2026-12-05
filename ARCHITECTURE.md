# Gigsy architecture

## 1. Diagram

```
 Browser ──HTTPS──► Caddy 2.11.9 (reverse_proxy only, HSTS, tls internal)        [docker profile "https"]
    │                         │
    └──── http://localhost:3100 (dev / checker) ─┐
                                                  ▼
                 Nuxt 4 app (port 3100) — pages + server/api/[...path].ts (allow-listed forwarder)
                                                  │ cookie, x-request-id, x-forwarded-for/proto
                                                  ▼
          FastAPI gateway (8300): accounts · Argon2 · JWT cookies · Redis sliding-window limits · daily model budget
                                  proxy · results · 3 leaderboards · Career Passport · /internal/results
                 │ x-internal-secret, x-player-id, x-request-id     ▲ POST /internal/results (internal secret)
       ┌─────────┼───────────────────────────┬─────────────────────┤
       ▼                     ▼                          ▼
 mystery (8301)        kitchen (8302)              quiz (8303)
 LangChain+LangGraph   CrewAI agents/tasks/flow    Google ADK writer + parallel Workflow panel
 SqliteSaver           background jobs             in-memory episodes, server timer
       └──────────── shared/ (settings · practice model · model client · recorder · logs) ─────────┘
                                                  ▼
                Any OpenAI-compatible model, chosen per player ("AI brain", models.json):
                OpenAI (gpt-6-luna / gpt-6-sol) · local Ollama / LM Studio · OpenRouter, Gemini, Anthropic, …

 PostgreSQL (users, refresh tokens, reset tokens, revoked tokens, results, unlocks)   Redis (rate limits)   Mailpit
```

## 2. Why each framework

- **LangGraph → Midnight Mansion.** One long case with branching actions (ask, search, files, accuse), a typed
  shared state that only grows, a pause for a human ("Are you sure?") before an irreversible verdict, and a game that
  must survive a refresh or restart. Those are exactly a router + nodes, `interrupt()`, and a checkpointer.
- **CrewAI → Fridge Wars.** A team with job titles hands work along a pipeline (inspector → chef → nutritionist →
  critic), each returning a fixed shape, with a bounded loop back to the chef. That is Agents + Tasks with
  `output_pydantic`, plus a Flow with a router.
- **Google ADK → Quiz Showdown.** Five agents must answer the same question at the same moment without seeing the key
  or each other, then be joined. That is a fan-out/join `Workflow` with `include_contents="none"`, and `adk web`
  shows each agent's input and output while building.

## 3. The path of one click (asking a suspect a question)

1. The page calls `POST /api/games/mystery/games/{id}/ask` on **Nuxt** (same origin). The browser sends the HttpOnly
   `gigsy_access` cookie automatically; page scripts cannot read it.
2. `web/server/api/[...path].ts` checks the path and method against its allow-list (404/405 otherwise, and 400 if the
   address has a query string), creates an `x-request-id`, sets `x-forwarded-for` from the socket address (trusting a
   forwarded address only from its own proxy, Caddy), and forwards the body and cookie to the gateway.
3. The **gateway** `current_player()` decodes the JWT with HS256 only (never `none`), requires `exp/iat/sub/jti`,
   checks the `jti` is not revoked, the player still exists and `ver` equals the player's `token_version`.
   Failure → **401**; the page then tries `POST /api/auth/refresh` once (refresh token rotation) and otherwise sends the
   player to `/login`.
4. Rate limits run before forwarding: `action` (30/min per player), `new_game` (10/h), `poll` for GETs, and the daily
   model budget for model-using actions. Over the limit → **429** with `Retry-After`; the page shows
   "Try again in N seconds".
5. `proxy.forward()` checks `ALLOWED_PATHS` again and calls `http://mystery:8301/games/{id}/ask` with
   `x-internal-secret`, `x-player-id` (database id) and `x-player-game-id` (public Game ID for logs).
6. The **mystery** service rejects calls without the secret (**403**), checks the game belongs to that player
   (**404** otherwise), cleans the question, and runs one turn of the graph. Suspect words stream back as NDJSON
   (`start`, `token`…, `done` with the new public game state). The gateway and Nuxt pass the stream straight through.
7. When a game ends, the game service calls `POST /internal/results` on the gateway with the internal secret. The
   gateway records it once (`game_ref` is unique) and clears that game's leaderboard cache. The page can never post
   a result: the path doesn't exist behind Nuxt or the gateway's public routes.

### Failure paths and what the player sees

| Failure | Where it is caught | What the player sees |
|---|---|---|
| Not signed in / token expired or tampered | gateway `current_player` → 401 | Silent refresh, else the sign-in page |
| Too many requests | gateway limiter → 429 + `Retry-After` | "Too many requests… Try again in N seconds." |
| Daily model budget used | gateway → 429 | "Gigsy City is closing for today! Come back tomorrow for more shifts." |
| Game service down | gateway proxy → 503 | "This building is closed right now. Try another one!" (other games keep working) |
| Game service slow | gateway timeout (60 s) → 504 | "This building is taking too long. Please try again." |
| Model fails or times out | game service (1 retry) | Mansion: "The suspect went quiet", state unchanged. Kitchen: job failed, nothing served. Quiz: round replayed, scoreboard intact |
| Bad input | game service / gateway → 400/422 | A plain message, never an echo of the input or a stack trace |

All errors use one shape: `{"error": {"code": "...", "message": "..."}}`.

## 3b. Model-agnostic AI brains

1. A grown-up connects models in `.env` (keys) and `models.json` (friendly brains). `shared/models.py` resolves a brain
   id to provider, model, base URL, key and prices, server-side only.
2. `GET /api/models` lists brains with `ready` flags (configured, and for local brains, reachable). The page shows only
   names, emojis, descriptions and traits. `POST /api/me/model` saves the player's choice (`users.model_profile`) if
   the brain is ready.
3. On every game call the gateway sends `x-model-profile` with the player's ready choice (or the default). Each game's
   request middleware stores it in a context variable that follows the request into LangGraph threads, CrewAI
   background jobs and ADK's `asyncio.to_thread` calls.
4. The model adapters (`mystery/llm.py`, `shared/llm.py`) build an OpenAI-compatible client for that brain. A brain
   that isn't set up fails safely: "This AI brain isn't set up yet. Ask a grown-up, or pick another brain."
5. Logs and the call recorder include the brain and model name, so cost and quality can be compared per brain.

## 4. Endpoints

Public (browser → Nuxt → gateway):

| Method | Path | Notes |
|---|---|---|
| GET | `/api/health` | Gateway + games status, whether password reset is on, practice/live mode |
| POST | `/api/auth/register` | email, username, password, password_again → sets cookies |
| POST | `/api/auth/login` | email, password (5 failures / 15 min per IP+email) |
| POST | `/api/auth/logout`, `/api/auth/logout-all` | Revoke this token / every token of the player |
| POST | `/api/auth/refresh` | Rotating refresh token (reuse → whole family revoked) |
| POST | `/api/auth/forgot` | Always the same reply (3/h per IP+email) |
| POST | `/api/auth/reset` | token (from the link's `#fragment`, sent in the body), password, password_again |
| GET / DELETE | `/api/me` | Own profile / delete account (password) |
| POST | `/api/me/password`, `/api/me/username` | Need the current password |
| GET | `/api/me/passport` | Stamps, ranks, Sparks, free unlocks |
| GET | `/api/models` | AI brains (friendly fields + `ready`) and the player's current brain |
| POST | `/api/me/model` | Choose a brain (`profile`); refused if it isn't ready |
| POST | `/api/me/unlocks`, `/api/me/purchases` | Free unlock (server re-checks the Passport) / parent purchase stub |
| GET | `/api/leaderboard/{mystery,kitchen,quiz}` | Top 10 + own rank, 30 s cache |
| POST | `/api/games/mystery/games` | New case |
| GET | `/api/games/mystery/games/{id}` | Public state (no solution, no hidden suspect notes) |
| POST | `/api/games/mystery/games/{id}/{ask,search,files,accuse,confirm}` | `ask` streams NDJSON |
| POST | `/api/games/kitchen/orders` | ingredients, allergies, servings → background job (409 if one is running) |
| GET | `/api/games/kitchen/orders/{id}`, `/api/games/kitchen/orders/current` | Job progress and result |
| POST | `/api/games/kitchen/orders/{id}/feedback` | 👍/👎 for the dish |
| POST | `/api/games/quiz/games` | topic → episode with round 1 on air (no key) |
| GET | `/api/games/quiz/games/{id}` | Current round (no key) or last reveal; includes `server_time` and `deadline` |
| POST | `/api/games/quiz/games/{id}/{answer,next}` | One answer per round / close round and roll the next |

Internal only (never reachable from the page): `POST /internal/results` on the gateway; every route on the game
services (`127.0.0.1:8301–8303` locally, unpublished in Docker), all requiring `x-internal-secret`.

## 5. Data

PostgreSQL in development, SQLite in the Player build: `users` (case-insensitive unique email and username indexes,
Argon2 hash, `token_version`, public `game_id`), `refresh_tokens` (hash, family, used/revoked), `reset_tokens`
(hash only, 30 min, single use), `revoked_tokens` (`jti` until expiry), `results` (unique `game_ref`), `unlocks`.
Midnight Mansion state lives in a LangGraph SQLite checkpointer (one thread per game). Kitchen jobs and quiz episodes
are short-lived and kept in memory by their service.

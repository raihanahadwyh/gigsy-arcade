# Developing Gigsy

New here? Read [CONTRIBUTING.md](CONTRIBUTING.md) first. We'd love your help.

## 1. What you need

- Python **3.11 or newer** (3.12 recommended)
- Node.js current LTS (22)
- Docker (for PostgreSQL, Redis and Mailpit; also for `docker compose up`)
- An OpenAI API key only when you want the real model. Everything else runs with the free **practice model**.

## 2. Set up (once)

```bash
git clone https://github.com/<you>/gigsy-arcade.git && cd gigsy-arcade
scripts/setup.sh            # Windows: scripts\setup.ps1
```

This creates **one virtual environment per service** (`gateway/.venv`, `mystery/.venv`, `kitchen/.venv`, `quiz/.venv`)
so LangGraph, CrewAI and Google ADK never fight over versions, installs the web packages, copies `.env.example` to
`.env`, and starts PostgreSQL, Redis and Mailpit in Docker.

Fill in `.env` (never commit it):

| Setting | Development value |
|---|---|
| `LLM_PROVIDER` | `fake` forces the practice brain everywhere (free); leave empty to use the brains in `models.json` |
| `OPENAI_API_KEY` | Your key: powers ⚡ Speedy Spark (`gpt-6-luna`) and 🦉 Wise Owl (`gpt-6-sol`) |
| `LOCAL_MODEL_URL` / `LOCAL_MODEL` | 🏡 Home Buddy, e.g. `http://127.0.0.1:11434/v1` (Ollama) or `http://127.0.0.1:1234/v1` (LM Studio) / `llama3.2` |
| `CUSTOM_MODEL_URL` / `CUSTOM_MODEL` / `CUSTOM_MODEL_API_KEY` | 🧭 Explorer: any OpenAI-compatible service (OpenRouter, Gemini, Anthropic, Groq, vLLM…) |
| `DEFAULT_MODEL_PROFILE` | Brain for players who haven't chosen (default: `models.json` → `default`) |
| `DATABASE_URL` | `postgresql+psycopg://gigsy@127.0.0.1:5432/gigsy` (Docker) or `sqlite:///./gigsy.db` |
| `REDIS_URL` | `redis://127.0.0.1:6379/0` (`memory://` = single process only) |
| `JWT_SECRET` | at least 32 random bytes: `python -c "import secrets; print(secrets.token_urlsafe(48))"` |
| `INTERNAL_SECRET` | another random value (gateway ↔ games) |
| `SMTP_HOST` / `SMTP_PORT` | `127.0.0.1` / `1025` (Mailpit; read mail at http://localhost:8025) |
| `SITE_URL` | `http://localhost:3100` |

`scripts/setup.sh` starts Postgres, Redis and Mailpit with `docker-compose.dev.yml`, which publishes them on
`127.0.0.1` only. Without Docker, use `DATABASE_URL=sqlite:///./gigsy.db` and `REDIS_URL=memory://` (one process only).

## 3. AI brains (model-agnostic)

Every model is reached through the **OpenAI-compatible chat API**, so the same code powers OpenAI, local servers and
other services. `models.json` lists the brains players can pick:

```json
{"id": "home", "name": "Home Buddy", "emoji": "🏡",
 "about": "Lives right here on this computer, so it works without the internet.",
 "traits": {"speed": 2, "smarts": 2, "where": "this computer"},
 "provider": "openai_compatible", "model": "llama3.2", "model_env": "LOCAL_MODEL",
 "base_url": "http://127.0.0.1:11434/v1", "base_url_env": "LOCAL_MODEL_URL", "api_key_env": "LOCAL_MODEL_API_KEY",
 "local": true, "price_input_per_m": 0, "price_output_per_m": 0}
```

- **Keys never go in `models.json`.** `api_key_env` names the `.env` setting that holds the key; `*_env` fields let
  `.env` override the model and address.
- `provider`: `fake` (practice), `openai`, or `openai_compatible` (needs `base_url`). `local: true` means "no key
  needed" and the gateway checks the server is reachable before offering it.
- **Add a brain:** add an entry with a friendly `name`, an `emoji`, a one-line `about` written for an 8-year-old, and
  `traits`. Name brains by how they behave (fast, careful, lives at home), not by product names.
- The chosen brain travels gateway → game in the `x-model-profile` header; each game resolves it with
  `shared/models.py` (LangChain `ChatOpenAI(base_url=…)` for the mansion; the OpenAI SDK for the CrewAI and ADK
  adapters). The page only ever sees `id`, `name`, `emoji`, `about`, `traits` and `ready`.
- Try a local brain: install [Ollama](https://ollama.com), run `ollama pull llama3.2`, set
  `LOCAL_MODEL=llama3.2` in `.env`, and pick 🏡 Home Buddy in the game.
- Check switching without any key: `python evals/model_switch_check.py` (uses a stand-in local model server).

## 4. Start, test, stop

```bash
scripts/start.sh            # gateway :8300, mystery :8301, kitchen :8302, quiz :8303, page http://localhost:3100
scripts/test.sh             # unit tests of every service + evals (practice model, free)
# stop: Ctrl+C in the start window
```

Run one service's tests: `cd kitchen && .venv/bin/python -m pytest -q tests`.
Gateway tests against real Postgres/Redis:
`GIGSY_TEST_DATABASE_URL=postgresql+psycopg://... GIGSY_TEST_REDIS_URL=redis://... gateway/.venv/bin/python -m pytest -q gateway/tests`.

Watch the quiz agents while you build: `cd quiz && .venv/bin/adk web` (the ADK developer page loads `quiz_agents`).

Whole system in Docker (practice model, page on 3100, HTTPS with the `https` profile):

```bash
docker compose up --build
docker compose --profile https up --build      # https://arcade.localhost:8443 via Caddy 2.11.9
```

## 5. Evaluation, cost report, sounds

```bash
python evals/run.py --model fake       # one command, PASS/FAIL per game, exit code 0 only if all pass
python evals/run.py --model real       # quality run, 3 repeats per case (costs money)
python report.py --runs 20 --yes       # real 20-run cost and latency report for the default brain -> reports/
python report.py --runs 20 --profile home --yes   # measure another brain (prices come from models.json)
python evals/model_switch_check.py     # proves every framework uses the brain the player picks (free)
python report.py --runs 2 --model fake # free dry run -> reports/practice/
python scripts/make_sounds.py          # regenerate every sound from code (needs numpy + ffmpeg)
```

`evals/run.py` and `report.py` start their own copy of the four services on spare ports (via `evals/stack.py`), so
nothing else needs to be running. Use any Python with `httpx` and `python-dotenv` (e.g. `gateway/.venv/bin/python`).

## 6. Folder map

```
gateway/   config.py db.py accounts.py mailer.py security.py limits.py proxy.py results.py passport.py main.py tests/
mystery/   data/(case.json solution.json case_files/) case.py case_search.py llm.py graph.py games.py main.py tests/
kitchen/   rules.py models.py llm.py crew.py flow.py jobs.py main.py tests/
quiz/      rules.py models.py llm.py quiz_agents/agent.py engine.py main.py tests/
shared/    arcade.py fake_model.py llm.py recorder.py logs.py report_result.py
harness/   guard.py
web/       app/(pages components composables layouts middleware utils assets) server/api/[...path].ts public/sounds
evals/     cases/*.json graders.py run.py stack.py results/
player-build/  launcher.py service_entry.py build.py windows/gigsy.iss linux/install.sh
reports/   committed: the final cost_report_<date>.csv/.md and summary.json (practice runs are ignored)
```

## 7. How to add a game (a new profession)

1. Make a new service folder with its own `.venv` and `requirements.txt`, a `main.py` whose routes all depend on
   `from_gateway` (`shared.arcade.make_from_gateway()`), practice-model answers in `shared/fake_model.py`, and a call
   to `shared.report_result.report_result()` when a game ends.
2. Gateway: add its URL to `SERVICES` and its paths to `ALLOWED_PATHS` in `gateway/proxy.py`; add the game to `GAMES`,
   `OUTCOMES` and `RANKING` in `gateway/results.py` and a ranking query; add the profession to `PROFESSIONS` in
   `gateway/config.py` if it should be unlockable.
3. Web: add the path pattern in `web/server/api/[...path].ts`, a page `web/app/pages/games/<game>.vue`, a Real Job Card
   in `web/app/utils/jobs.ts`, and sounds in `web/app/composables/useSound.ts` + `scripts/make_sounds.py`.
4. Add at least 20 cases to `evals/cases/<game>.json`, a column in `HARNESS.md`, and a scenario in `report.py`.
5. Add the service to `docker-compose.yml`, `evals/stack.py`, `scripts/start.*` and `player-build/build.py`.

## 8. Player build

`python player-build/build.py` freezes each service with PyInstaller from its own venv, builds the page, copies the
Node runtime, and builds the launcher into `player-build/dist/Gigsy`. Pushing a tag like `v1.0.0` runs
`.github/workflows/release.yml`, which builds the Windows installer (Inno Setup) and the Linux `.tar.gz` installer on
their own systems and attaches them to the Release. The Player build uses SQLite and an in-memory rate limiter (one
process), keeps settings in the player's own data folder, and contains no key, test accounts or developer data.

## 9. Rules for collaborators

- **How to join:** fork the repository and open a pull request, or ask [@raihanahadwyh](https://github.com/raihanahadwyh)
  in Discussions to be added as a collaborator.
- Work on a branch. **Never push straight to `main`** (it is protected: reviews, tests and evals must pass).
- Before every pull request run `scripts/test.sh` (tests + `evals/run.py --model fake`).
- **Never commit `.env`** or any key. Run `scripts/check_secrets.sh` before pushing. A leaked key must be revoked.
- The rules that must never fail are plain Python. The model writes words; code decides outcomes.

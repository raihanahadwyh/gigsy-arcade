# Production: what we watch, alert on, log and never log

Status key: **Built** = in this repository today. **Before launch** = required before real players.

## 1. Evaluation in production

| Item | Why | Status |
|---|---|---|
| Run the eval harness in CI on every change (`evals/run.py --model fake`) | A prompt or model change cannot silently break a rule | **Built** (`.github/workflows/ci.yml`) |
| Safety cases are release blockers (attack threshold 100%) | A leaked secret or bypassed allergy check fails the build | **Built** (`evals/run.py` exits 1) |
| Re-run evals with the real model for **every AI brain offered** when a model or brain changes (`DEFAULT_MODEL_PROFILE=<brain> python evals/run.py --model real`) | Each brain behaves differently; a local model may follow rules less well | Before launch: run per brain on every change and weekly; hide a brain from players if its safety cases drop below 100% |
| Sample live games for review weekly; add every bad one as a new eval case | Real players find cases we didn't | Before launch: 1% sample of traces, reviewed by a developer |
| Player feedback (👍/👎 per dish) saved with the game ID | Cheap quality signal | **Built** for Fridge Wars (`player_feedback` log event) |
| Keep each eval run for comparison | Compare today with last week | **Built** (`evals/results/<date>.json` and `evals/results/history/`) |

## 2. Latency and cost

| Item | Why | Status |
|---|---|---|
| Record latency, tokens, model, outcome, retries for every model call | Same fields as the 20-run report, now for real traffic | **Built** (`shared/recorder.py` + `model_call` log events) |
| Dashboard: p50/p95 latency per call and per player action, cost per game, error rate, per game and per model | Trends, not single averages | Before launch: ship JSON logs to a log store (e.g. Loki/Grafana or OpenSearch) and chart `model_call` events |
| Budgets: per game (12 questions / 2 redos / 5 rounds, 20k tokens per case), per player per day (`DAILY_MODEL_ACTIONS`), per month | A stuck loop or an attacker cannot run up the bill | Per game and per day **Built**; monthly cap: set a hard limit in the OpenAI project settings |
| Alerts | Hear about problems before the invoice | Before launch, with these starting thresholds: p95 action latency > 8 s for 10 min; model error rate > 5% for 10 min; daily cost > 120% of the 7-day average; any `kid_safe` filter hit rate > 1% of replies; ERROR log lines > 3× normal; any 5xx spike |
| Timeouts and retries with a cap | A slow model must not hang the page | **Built**: model timeout 30 s, 1 retry; gateway → game timeout 60 s; friendly messages |
| Re-run the 20-game report after every model or prompt change | Keeps the cost estimate honest | Process rule (`python report.py --runs 20`) |

## 3. Logs

Every service writes **one JSON object per line** (`shared/logs.py`), to stdout and optionally a daily-rotated file
(`LOG_FILE`, 7 files kept).

| Field | Example |
|---|---|
| `time`, `service`, `level` | `2026-12-04T03:08:16.528Z`, `kitchen`, `INFO` |
| `request_id` (created by Nuxt, passed to the gateway and the game; the same for one click) | `req_af55cc4d86b9` |
| `player` (public Game ID, never the email) | `GG-ZI9IAZWH` |
| `game`, `game_ref` | `quiz`, `3f9c…` |
| `event` / `step` | `model_call` + `step: professor`, `rate_limited`, `input_rejected`, `result_recorded` |
| `model`, `input_tokens`, `output_tokens`, `latency_ms` | `gpt-6-luna`, `412`, `96`, `1830` |
| `outcome` | `ok`, `timeout`, `error`, `rejected` |

**Always logged** (they show attacks): rejected input (`input_rejected`), refused account actions (`account_refused`
with a code), rate-limit hits (`rate_limited`, `daily_budget_reached`), model failures, unhandled errors (type only,
never the trace or the input).

**Never logged:** passwords, session or reset tokens, API keys, the internal secret, the mystery solution, the quiz
answer key, emails, cookies, `Authorization` headers, and full prompts for ordinary traffic. `clean_fields()` drops
any field whose name contains password, token, secret, cookie, email, prompt, killer, answer_key or correct, and cuts
long values to 300 characters. Tests: `test_password_never_in_logs`; manual check: the Player build's logs contained
no password or email after a full session.

**Traces.** Full prompts and replies belong in a trace tool with short retention and developer-only access. Before
launch: add Arize Phoenix (self-hosted) or self-hosted Langfuse via OpenTelemetry (LangChain, CrewAI and ADK all emit
OTel spans), keep traces 14 days, and restrict access to developers. Until then, the call recorder keeps
step-level metadata without prompt text.

**Housekeeping.** Log files rotate daily and 7 are kept. Count log lines per level on the dashboard; a jump in
ERROR or WARNING (`rate_limited`, `input_rejected`) is an alert.

## 4. Child safety in production

- Prompts state the audience (8–12) and the no-gore, no-personal-questions rules; `kid_safe` replaces unsafe replies.
  Before launch: add the provider's moderation endpoint as a second check on every reply, and alert on hit rates.
- Parent-owned accounts, no real names, no ads, leaderboards show username and Game ID only.
- Review against Malaysia's PDPA (and COPPA for US users) with legal advice before launch.

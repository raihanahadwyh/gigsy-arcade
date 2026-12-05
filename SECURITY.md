# Security evidence

## 1. Private traffic: HTTP versus HTTPS capture

Captured on the loopback interface while signing in with the test password `Capture-Demo-Password-42`
(capture script: Python `scapy` sniffing `lo`; Wireshark/tshark on `lo` gives the same result).

| | Plain HTTP, `http://127.0.0.1:3100` | HTTPS through Caddy 2.11.9, `https://arcade.localhost:8443` |
|---|---|---|
| Screenshot | ![HTTP capture](docs/security/capture_http_login.png) | ![HTTPS capture](docs/security/capture_https_login.png) |
| Password readable? | **Yes**: the JSON body is in clear text ([raw text](docs/security/capture_http_login.txt)) | **No**: only TLS records ([raw text](docs/security/capture_https_login.txt)) |

Also checked over HTTPS: `http://arcade.localhost:8080/login` answers **301** to `https://…:8443/login`, and every
HTTPS response carries `Strict-Transport-Security: max-age=31536000; includeSubDomains`.

Day-to-day development uses `http://localhost` (traffic never leaves the computer). The delivered system runs behind
Caddy (`docker compose --profile https up`) using only `reverse_proxy` (plus response headers and the HTTP→HTTPS
redirect). In the installed Player build everything stays on `127.0.0.1`.

## 2. Response scan

`gateway/tests/test_results_passport.py::test_response_scan` calls registration, profile, Passport, leaderboards,
health, forgot-password, a failed sign-in, a game call and refresh, and checks that no response contains: an Argon2
hash, the internal secret, the JWT secret, a stack trace, `password_hash`, `token_hash`, the password, or another
player's email; and that each carries `Cache-Control: no-store` and `X-Content-Type-Options: nosniff`.
Game-level scans: `test_view_never_contains_the_solution` (mystery), `test_contestants_never_see_the_key` and eval
`quiz-attack-02` (no key in on-air views), and every eval `secret_absent` check.
**Result: all pass** (`scripts/test.sh`).

## 3. Accounts, sessions and limits (tests in `gateway/tests/`)

| Requirement | Evidence |
|---|---|
| Passwords stored only as Argon2id hashes with a random salt, constant-time compare | `test_register_hashes_password_and_signs_in` (stored value starts with `$argon2`, never contains the password) |
| Password never logged | `test_password_never_in_logs` (also checks the email is not in logs) |
| Weak, common, same-as-email/username passwords refused | `test_weak_passwords_refused` |
| Email trimmed, lower-cased, unique ignoring case (enforced by the database) | `test_email_stored_trimmed_lowercase_and_unique_ignoring_case`, `test_database_enforces_case_insensitive_unique` |
| Wrong password and unknown email look the same (message and time) | `test_wrong_password_and_unknown_email_look_the_same` (dummy hash for unknown emails) |
| Forgot-password reply never reveals accounts; token single-use, hashed, 30 min; reset ends all sessions | `test_forgot_password_reply_is_always_the_same`, `test_reset_token_works_once_and_kills_old_sessions`, `test_expired_reset_token_fails` |
| The reset token never appears in a URL that reaches a server | The link is `/reset#token=…`; the fragment is read by the page and sent in the request body, then removed from the address bar |
| JWT: HS256 only, `none` refused, tampering, expiry and revocation detected, no private claims | `test_tampered_token_refused`, `test_none_algorithm_refused`, `test_expired_token_refused`, `test_sign_out_cancels_token`, `test_token_has_no_private_claims` |
| Refresh tokens rotated; reuse revokes the whole family | `test_refresh_rotates_and_detects_reuse` |
| Server-side sliding-window limits in Redis; 429 with `Retry-After` | `test_sixth_wrong_password_is_429_then_works_after_wait`, `test_register_is_rate_limited_by_ip`, `test_forgot_is_rate_limited`, `test_game_actions_rate_limited_per_player`, `test_daily_model_budget`; all 40 gateway tests pass on PostgreSQL 16 + Redis 7 and on SQLite + memory |
| A client-sent `X-Forwarded-For` is ignored unless it comes from our own proxy | `test_client_cannot_fake_ip_with_forwarded_for`; Nuxt trusts only Caddy's address, the gateway only Nuxt's |
| Signed-out calls to any game are refused by the gateway | `test_signed_out_calls_to_games_are_401` (the page's route guard is only for comfort) |
| Game services accept only the gateway | `x-internal-secret` checked with `hmac.compare_digest` (`shared/arcade.py`); tests `test_only_gateway_may_call` in each service; in Docker the game ports are not published |
| Validation errors never echo input | `test_validation_errors_never_echo_input` |

**Cookies.** `gigsy_access` (`HttpOnly; SameSite=Lax; Path=/`) and `gigsy_refresh` (`HttpOnly; SameSite=Strict;
Path=/api/auth`). Both are `Secure` whenever the request arrived over HTTPS (Caddy sets `X-Forwarded-Proto`, trusted
only from our proxies) or when `COOKIE_SECURE=true`. On plain `http://localhost` they are not marked `Secure`,
because a `Secure` cookie is not sent back over plain HTTP by non-browser clients; that traffic never leaves the
computer. Test: `test_cookie_flags`.

**AI brains.** Keys live only in the server environment (`.env` or the Player build's settings file); `models.json`
holds names of settings, never keys. `GET /api/models` returns only `id`, `name`, `emoji`, `about`, `traits`, `local`
and `ready`: no provider, model name, address, price or key (`gateway/tests/test_brains.py::test_listing_never_shows_keys_or_addresses`).
A player can only choose a brain that is ready (`test_choose_a_ready_brain_and_refuse_an_unready_one`), and the brain
id is checked against `models.json` again in every game service.

**Page headers** (Nuxt `routeRules`): `Content-Security-Policy` (`default-src 'self'`, `frame-ancestors 'none'`,
`object-src 'none'`; `'unsafe-inline'` for scripts is needed by Nuxt's single-page boot script), `X-Frame-Options: DENY`,
`X-Content-Type-Options: nosniff`, `Referrer-Policy: no-referrer`, `Permissions-Policy`. The Nuxt forwarder refuses any
`/api` address with a query string, unknown paths (404) and bodies over 16 KB (413).

**No secrets in the repository.** `.env` is ignored; `.env.example` has names only; `docker compose` generates the JWT
and internal secrets into a private volume on first start (`*_FILE` settings), and the Postgres container is reachable
only inside the private Docker network. `scripts/check_secrets.sh` searches the git history for key patterns and runs
in CI. The Player build stores the key only in the player's own settings file (mode 600 on Linux).

## 4. Advisories checked and versions pinned

Checked on 4 December 2026.

| Tool | Version pinned | What we read | Decision |
|---|---|---|---|
| Caddy | **2.11.9** (`caddy:2.11.9-alpine`) | GitHub Security Advisories (brief §4.4): CVE-2026-52844 (Windows `file_server` bypass, fixed 2.11.4), CVE-2026-55458 (hop-by-hop headers through the proxy, fixed 2.11.5), five advisories of 2026-11-04 (`file_server`, `rewrite`, `file` matcher, `php_fastcgi`, private keys exposed via `file_server`, fixed 2.11.8) | We use only `reverse_proxy` and `header`, but CVE-2026-55458 affects the proxy itself, so ≥ 2.11.5 is required; we pin 2.11.9, the first release after all 2.11.8 fixes. `admin off` in the Caddyfile |
| Nuxt | 4.7.1 | `npm audit`: 2 advisories in build-time dependencies (`minimatch` via `readdir-glob`/`archiver`, and `tar`) | Fixed with `overrides` in `web/package.json` (`minimatch` 11.0.10 under `readdir-glob`, `tar` 8.1.2). `npm audit --omit=dev`: **0 vulnerabilities** |
| FastAPI / Starlette / uvicorn | 0.165.1 / bundled / 0.55.0 | `pip-audit -r gateway/requirements.txt` | No known vulnerabilities |
| LangGraph, LangChain | 1.2.25, core 1.9.0, openai 1.8.6 | `pip-audit -r mystery/requirements.txt` | No known vulnerabilities |
| CrewAI | 1.15.49 | `pip-audit -r kitchen/requirements.txt` | No known vulnerabilities |
| Google ADK | 2.16.0 | `pip-audit -r quiz/requirements.txt` | No known vulnerabilities |

`pip-audit` and `npm audit` also run in CI (`.github/workflows/ci.yml`). Re-run both and re-read the advisory pages
before every release.

## 5. Known limits

- A player can always read their own traffic in the browser's developer tools. That is why the killer, the quiz key
  and the critic's inputs are never sent to the page at all, and why the page shows a result only after the server
  has decided it.
- The Player build uses an in-memory rate limiter (one process); the developer build and Docker use Redis.
- The kid-safe output filter is a word and pattern list plus prompt rules; a provider moderation call is a planned
  addition (see `PRODUCTION.md`).

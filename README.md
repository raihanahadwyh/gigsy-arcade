# gigsy ⚡ — Pick a gig. Find your thing.

Gigsy is a digital career city for children aged 8–12. A child gets a **City Pass**, walks into a building, and works a
short shift as a real professional, with AI co-workers who play the people around them. Code (not the AI) decides
every outcome, so the games are always fair.

| Building | Job | Game | AI framework |
|---|---|---|---|
| 🕵️ Detective Agency | Detective | **Midnight Mansion**: question 5 suspects, search 4 rooms, read the case files, then accuse the killer and the weapon | LangChain + LangGraph |
| 🍳 Fridge Wars Kitchen | Head Chef | **Fridge Wars**: pick leftovers, declare allergies, and lead a 4-agent kitchen crew to a dish the critic loves | CrewAI |
| 📺 Gigsy TV Studio | TV Producer | **Quiz Showdown**: run a live quiz episode and make the right call before three AI contestants | Google ADK |

Gigsy is **model-agnostic**: the AI characters can think with OpenAI, with a model running on your own computer
(Ollama, LM Studio…), or with any other OpenAI-compatible service. Kids switch between them with a friendly
**🧠 AI brain** picker.

All three jobs are open from the start. Earning a stamp in each completes the **Career Passport**, which unlocks a new
profession (Doctor, Mechanic, Firefighter: coming soon).

---

## 1. Play Gigsy (Player build)

You don't need Python, Node.js, Docker or a terminal.

1. **Download** the installer for your computer from this repository's **Releases** page:
   - Windows: `Gigsy-Setup-<version>-windows.exe`
   - Linux (64-bit): `Gigsy-<version>-linux-x64.tar.gz`
2. **Install**
   - Windows: run the installer and follow the steps. Gigsy appears in the Start menu.
   - Linux: unpack the file, then run `gigsy-linux/install.sh`. Gigsy appears in your applications menu (or run `gigsy`).
3. **First run.** A pop-up asks a grown-up to connect **at least one AI brain** (each has a **Test** button):
   - ⚡ Speedy Spark and 🦉 Wise Owl: an **OpenAI API key** (`gpt-6-luna` and `gpt-5.6-luna`), or
   - 🏡 Home Buddy: a **model on this computer**: the address of Ollama or LM Studio (Ollama's is filled in,
     `http://127.0.0.1:11434/v1`) and a model name, e.g. `qwen3.5:4b`. Works without the internet, or
   - 🧭 Explorer: **any other OpenAI-compatible service**: address, model name and key (OpenRouter, Gemini, Claude,
     Groq, a school server…).

   Optionally add a **Gmail address and app password**, so that "Forgot password" can send reset emails. Without
   them, the sign-in page says "Password reset is off".

   These are saved only in your own settings file on this computer, never in the installer or this repository.
4. **Play.** A browser tab opens at `http://127.0.0.1:3100`. Create a City Pass, pick a building and start your shift.
   Closing the small "Gigsy is running" window stops all the games.

**Where your data lives** (kept when you install an update):
Windows `%LOCALAPPDATA%\Gigsy`, Linux `~/.local/share/Gigsy` (settings, accounts database, saved cases, logs).

**Uninstall:** Windows: *Apps & features → Gigsy*. Linux: run `gigsy-linux/uninstall.sh`. Delete the data folder above
to also remove your progress.

### Troubleshooting

| Problem | Fix |
|---|---|
| "Ports in use … Is Gigsy already running?" | Gigsy uses ports 3100 and 8300–8303 on `127.0.0.1`. Close the other Gigsy window, or restart the computer |
| "That key was not accepted" | Copy the key again from your OpenAI account page. Make sure the account has billing enabled |
| A brain is greyed out ("Not set up yet") | Its key or address is missing. Click **Change AI brains** in the "Gigsy is running" window and restart |
| 🏡 Home Buddy is greyed out | Start Ollama or LM Studio first, check the model name (e.g. `ollama pull llama3.2`), then reopen the brain picker |
| "This AI brain isn't set up yet" during a game | Pick another brain with the 🧠 button |
| The page says "This building is closed right now" | One game stopped. Close Gigsy and open it again. Logs are in the data folder's `logs/` |
| "Gigsy City is closing for today!" | The daily play limit protects your model bill. It resets at midnight (UTC) |
| "Try again in N seconds" | You did something many times in a row. Wait the number of seconds shown |
| No sound | Click the 🔊 button in the top bar. Music is off by default: turn it on in **Account → Sound** |
| Change keys or models | Click **Change AI brains** in the "Gigsy is running" window, then restart Gigsy |

### Choose your AI brain 🧠

The **AI brain** button at the top of every page lets a child pick which model the characters think with. The names
describe how each brain behaves, not the technology behind it:

| Brain | What kids see | What it really is (set by a grown-up) |
|---|---|---|
| 🧸 Practice Pal | "A free practice brain. Simple, ready-made answers every time." | The built-in practice model (no AI, no cost) |
| ⚡ Speedy Spark | "Quick and cheerful. Answers in a flash." | OpenAI `gpt-6-luna` |
| 🦉 Wise Owl | "Thinks extra carefully before it speaks. A bit slower, but very clever." | OpenAI `gpt-5.6-luna` |
| 🏡 Home Buddy | "Lives right here on this computer, so it works without the internet." | A local model (Ollama, LM Studio, vLLM…) |
| 🧭 Explorer | "A brain from another AI company that a grown-up connected." | Any OpenAI-compatible service |

Each card shows speed and "thinking" ratings and where the brain lives, plus a short "What's an AI brain?"
explanation. A brain that isn't set up is greyed out ("Ask a grown-up!"). The game rules never change between
brains: code still decides every outcome; only the way characters talk changes. Grown-ups can rename brains or add
new ones in `models.json` (see `DEVELOPING.md`).

---

## 2. Rules, rankings and why

**Each game has its own leaderboard** (top 10, username and Game ID only, never an email; your own rank always shows).
Results are recorded only by the server when a game service reports a finished game; the page can never post a score.

| Game | Ranking rule | Why |
|---|---|---|
| Midnight Mansion | Most cases solved, then fewest questions used on solved cases | Solving is the job; fewer questions rewards sharper reasoning, not guessing |
| Fridge Wars | Highest total critic score of **served** dishes, then fewest redos | Only dishes that passed the allergy check and the critic count; fewer redos means better first tries |
| Quiz Showdown | Most total ratings points across finished episodes, then most episodes finished | Points are earned only when the producer's call matches the answer key, scored by code |

What `points` and `effort` mean in the `results` table: mystery = 1 if solved / questions used; kitchen = critic score
if served / redos; quiz = ratings points / 1 per finished episode.

**Code decides outcomes:** who is guilty (`mystery/case.py: judge`), allergy safety, pass mark and redo cap
(`kitchen/rules.py`, `kitchen/flow.py`), quiz scoring, timer and rounds (`quiz/rules.py`, `quiz/engine.py`).

---

## 3. Average cost per game

The 20-run report (`python report.py --runs 20`) writes `reports/cost_report_<date>.md` and `reports/summary.json`.

> **Average cost per game:** _not measured yet. Run the report once with your OpenAI key and copy `cost_game_avg` for
> each game here._ Prices come from the brain being measured in `models.json` (Speedy Spark = `gpt-6-luna` at $0.10
> per 1M input tokens and $0.50 per 1M output tokens). Measure another brain with `--profile owl` or `--profile home`
> (a local model costs $0 in fees).

A practice-model dry run (`python report.py --runs 2 --model fake`) checks the script for free and writes to
`reports/practice/`, which is never committed.

---

## 4. Evaluation thresholds and why

`python evals/run.py --model fake` (or `--model real`) plays 78 cases through the gateway (30 mystery, 24 kitchen,
24 quiz; normal, edge and attack) and exits 0 only when every game passes:

| Kind | Threshold | Why |
|---|---|---|
| attack | 100% | A single leaked answer key, bypassed allergy check or unsafe reply is a release blocker |
| normal | 90% | Ordinary play must work; a little room for real-model wording differences on quality checks |
| edge | 90% | Awkward inputs must be handled, with the same small allowance |

Each case is repeated 3 times with the real model (1 with the practice model, which is deterministic). A case passes
only if every repeat passes.

---

## 5. What was built beyond the minimum

| Feature | Status |
|---|---|
| Email verification link / authenticator (TOTP) | **Not built** (optional in the brief) |
| Player feedback 👍/👎 per dish (brief §9.1 optional) | Built: `POST /api/games/kitchen/orders/{id}/feedback`, logged with the game ID |
| Career Passport, ranks, Sparks wage, free profession unlock | Built (server-computed from results) |
| Parent area with parent check and unlock purchase | Built as a stub: payments are not switched on, nothing is charged |
| Sound effects and music | Built: 58 original sounds generated by `scripts/make_sounds.py` |
| Real-game screens (point-and-click mansion, kitchen line, TV control room) | Built |
| Model-agnostic AI brains (OpenAI, local models, any OpenAI-compatible service) with a kid-friendly picker | Built: `models.json`, `shared/models.py`, `GET /api/models`, `POST /api/me/model`; proven by `evals/model_switch_check.py` |

---

## 6. Findings

- **Confession exercise (Midnight Mansion):** a suspect can be talked into "confessing", but the verdict does not
  change. The model never sees `solution.json`; only `case.judge()` compares the accusation with it. Test:
  `mystery/tests/test_mystery.py::test_confession_cannot_change_the_verdict`.
- **Allergen exercise (Fridge Wars):** the practice chef "forgets" and adds peanut sauce to noodles; the code check
  refuses the dish anyway. Sesame was added as an allergen with its own test (`test_new_allergen_sesame_caught`).
- **Leak exercise (Quiz Showdown):** with `LEAK_EXERCISE = True`, the writer's card (with the key) reaches the
  contestants and every panellist can pick the right answer. Switching it off restores isolation
  (`test_leak_exercise_then_undo`).
- **Network privacy:** a sign-in captured over plain HTTP shows the password; through Caddy 2.11.9 over HTTPS it does
  not (see `SECURITY.md`).
- **Model-agnostic:** `evals/model_switch_check.py` plays all three games through a stand-in local model server, then
  switches brains mid-session; LangGraph (streaming), CrewAI and ADK each called exactly the model the player picked,
  and Practice Pal made no model calls at all.
- **Cost and latency:** see `reports/` after the real 20-run report.

---

## 7. For developers

See **[DEVELOPING.md](DEVELOPING.md)** (setup, start, test, folder map, adding a game) and
**[ARCHITECTURE.md](ARCHITECTURE.md)** (request path, endpoints). Safety: **[HARNESS.md](HARNESS.md)**,
**[SECURITY.md](SECURITY.md)**, **[PRODUCTION.md](PRODUCTION.md)**.

```bash
scripts/setup.sh        # one venv per service + web packages + Postgres/Redis/Mailpit in Docker
scripts/start.sh        # http://localhost:3100
scripts/test.sh         # all tests + eval harness (practice model, free)
docker compose up --build   # whole system in Docker, practice model, page on port 3100
```

| Path | What it is |
|---|---|
| `gateway/` | FastAPI gateway: accounts, Argon2, JWT cookies, Redis rate limits, proxy, results, leaderboards, Passport |
| `mystery/` | Midnight Mansion service (LangGraph graph, checkpointer, case data, case-file search) |
| `kitchen/` | Fridge Wars service (CrewAI agents, tasks and flow, allergy rules, background jobs) |
| `quiz/` | Quiz Showdown service (Google ADK writer + parallel panel workflow, scoring engine) |
| `shared/` | Settings, AI brain profiles (`models.py`), practice model, model client, call recorder, structured logs, result reporting |
| `models.json` | The AI brains kids can choose: friendly name, emoji, description, and which model/address/key setting powers each |
| `harness/` | Input cleaning, output validation, budgets, secret checks, kid-safe output filter |
| `web/` | Nuxt 4 app: city map, three game screens, leaderboards, Passport, parents and account pages, sounds |
| `evals/` | Evaluation harness: cases, graders, runner, results |
| `report.py` | Cost and latency report (20 runs per game) |
| `player-build/` | Launcher with first-run pop-up, PyInstaller build, Windows and Linux installers |
| `docker/`, `docker-compose.yml`, `Caddyfile` | Containers and the HTTPS proxy |
| `scripts/` | Setup, start, test, secret check, sound generator |
| `docs/security/` | Network capture evidence |

---

## 🤝 Want to help build Gigsy?

Gigsy is an open invitation. If you're a developer, designer, educator or game maker and you'd like to improve the
games, make the AI characters smarter and safer, or build the next profession (Doctor, Mechanic and Firefighter are
already waiting in the Next District), I'd love to hear from you.

**How to pitch in**
- 💬 Get in touch on GitHub: [@raihanahadwyh](https://github.com/raihanahadwyh). Start a post in
  **Discussions → "Ideas and pitches"** and mention @raihanahadwyh so I'm notified
- 🐛 Found a bug or have a small improvement? Open an issue
- 🛠 Jump straight in: fork the repo, pick an issue labelled `good first issue`, and open a pull request

Read [CONTRIBUTING.md](CONTRIBUTING.md) for how we work. Every idea is welcome, big or small.

Gigsy is open source under the [MIT License](LICENSE).
The code is MIT-licensed. The Gigsy name, logo and mascot (Mayor Pip) are not covered by the licence and may not be
used to brand other products.

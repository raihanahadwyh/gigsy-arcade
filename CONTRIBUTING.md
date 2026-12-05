# Contributing to Gigsy

Welcome! Gigsy is a career city for children aged 8–12, where kids try real jobs with AI co-workers. Every developer,
designer, educator and game maker is welcome to improve the games or help build new professions.

## Get in touch first for big ideas

For a new profession, a change of model or framework, or a redesign, start a post in
**Discussions → "Ideas and pitches"** and mention [@raihanahadwyh](https://github.com/raihanahadwyh) before writing a
lot of code, so the work fits the roadmap. Small fixes can go straight to a pull request. Found a bug? Open an issue.

## Where help is most wanted

- **New professions** in the Next District: Doctor, Mechanic, Firefighter (see "How to add a game" in `DEVELOPING.md`).
- **Better AI characters:** personas, tighter prompts, lower cost per game, stronger kid-safe output checks.
- **More eval cases and attack tests** for each game (`evals/cases/`).
- **Front-end polish:** animations, accessibility, mobile layout.
- **Original art, sound effects and music** (generated or contributed under the project's licence).
- **Translations**, Bahasa Malaysia first.
- **A curriculum map** of the skills each job practises (KSSR, Cambridge Primary).

## How to contribute

1. Fork the repository and create a branch (or ask to be added as a collaborator). Never push straight to `main`.
2. Follow `DEVELOPING.md` to set up. Use the practice model (`LLM_PROVIDER=fake`): it is free and repeatable.
3. Before opening a pull request, run `scripts/test.sh` (all tests + `python evals/run.py --model fake`).
4. Never commit `.env` or any key. Run `scripts/check_secrets.sh`.
5. Open a pull request with what you changed and why. Fill in the checklist in the template.

## Rules that never change

- **The model writes words; code decides outcomes.** Winners, scores, allergy safety, limits and timers are plain Python.
- **Secrets never enter a prompt or a response:** the mystery solution, the quiz answer key, and the player's raw text
  for the food critic.
- **Nothing that collects extra data about children.** No real names, photos, locations or tracking.
- **Every asset has a clear licence**, recorded in `CREDITS.md`.

## Licence of contributions

By opening a pull request, you agree that your contribution is released under the project's [MIT License](LICENSE).

Please read our [Code of conduct](CODE_OF_CONDUCT.md).

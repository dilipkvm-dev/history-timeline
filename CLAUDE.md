# CLAUDE.md

Standing rules for working on History Timeline. See README.md for what the project is.

## Project layout

- `frontend/`: React + TypeScript web app (Vite).
- `backend/`: Python FastAPI API.
- `data/`: import scripts and raw data files (`data/raw/` is git-ignored).
- `docs/`: design notes and decisions.

## Stack

- **Frontend:** React + TypeScript, built with Vite.
- **Map:** MapLibre GL.
- **Backend:** Python 3.12 + FastAPI.
- **Database:** PostgreSQL + PostGIS.

## Dates and years

- Store years as **signed integers**. BCE years are negative. **There is no year 0**:
  1 BCE = `-1`, 1 CE = `1`. Never store `0` as a year.
- Turn years into "BCE"/"CE" text **only for display** (e.g. `-44` → "44 BCE").
  Store, compare and calculate with the integers.
- Watch out for the missing year 0 when calculating spans: from 1 BCE to 1 CE is 1 year, not 2.

## Data

- **Every table holding historical content (polities, borders, places, events, people,
  links, rules) stores `source` and `licence` for each record. User tables (`app_user`,
  `saved_item`, `note`) do not.** Don't import data whose source or licence is unknown.

## Testing

- Write pytest tests for all new backend code.

## Explaining changes

- Explain every change in plain English for a reviewer who doesn't code: what changed, why,
  and how to check it. Do this in pull request descriptions and in summaries.

## Git workflow

- **Never push to `main`.**
- Work on a branch named after the ticket (e.g. `t1-structure`).
- Open a pull request against `main` for a person to review. Don't merge it yourself.
- **One ticket per pull request.** Keep pull requests small and focused; don't mix in
  unrelated changes.
- Use **Conventional Commit** messages: start with `feat:`, `fix:`, `docs:`, `test:` or
  `chore:` (e.g. `docs: add data import guide`).

## Dependencies

- **Ask before adding any new package or dependency** (frontend or backend), and explain
  why it's needed and what it does. Don't install it until the user agrees.

## Secrets

- Never put secrets (passwords, API keys, tokens) in code or committed files.
- Read them from environment variables. Local `.env` files are git-ignored; commit only a
  `.env.example` with placeholder values.

# Backend

The API that the frontend talks to. It reads historical events from the database and sends
them to the browser (for example, "all events between 500 BCE and 100 CE in Europe").

- **Built with:** Python 3.12 + FastAPI.
- **Database:** PostgreSQL with the PostGIS extension for map/location data.
- **Tests:** pytest. All new backend code needs tests.
- **Configuration:** settings and secrets come from environment variables, never from code.
- **Status:** read-only endpoints (below), plus the database tables (see "Database").

## Endpoints

All years are signed integers: BCE is negative, and there is no year 0.
Full details, with a "Try it out" button, are at <http://127.0.0.1:8000/docs> while the
server runs.

- `GET /health`: is the API running? Returns `{"status": "ok"}`. Needs no database.
- `GET /borders`: every border snapshot as one GeoJSON FeatureCollection.
- `GET /events?category=war,leader`: events, oldest first. `category` is optional.
- `GET /polities/{id}`: one realm's summary, government, key figures, rulers and
  snapshot years. Unknown id: 404.
- `GET /rulers?year=-200`: who ruled each realm that existed in that year (or its
  government, if no ruler matches). Year 0: 422.

## Layout

- `app/main.py`: the FastAPI app.
- `app/api.py`: the read-only endpoints.
- `app/models.py`: the database tables, described in Python (SQLAlchemy models).
- `app/seed_sample.py`: loads the sample data file into the database.
- `app/db.py`: reads the database address from the `DATABASE_URL` environment variable.
- `alembic.ini`, `migrations/`: Alembic migrations, the step-by-step scripts that create
  and change the database tables.
- `.env.example`: a template for your local `.env` file (copy it; never commit `.env`).
- `tests/`: pytest tests.
- `requirements.txt`: the packages the backend needs, with exact (pinned) versions.

## Running it on Windows (Git Bash)

You need Python 3.12 installed from python.org (tick "Add python.exe to PATH" in the
installer). Open **Git Bash** and run these commands one at a time.

### 1. Go to the backend folder

```bash
cd /c/path/to/history-timeline/backend
```

Replace `/c/path/to` with where you cloned the project. In Git Bash, `C:\Users\you` is
written `/c/Users/you`.

### 2. Create a virtual environment (first time only)

```bash
py -3.12 -m venv .venv
```

This makes a `.venv` folder. It is git-ignored, so it will never be committed.

### 3. Activate the virtual environment (every new Git Bash window)

```bash
source .venv/Scripts/activate
```

Your prompt now starts with `(.venv)`. To leave it later, run `deactivate`.

### 4. Install the requirements (first time, and whenever requirements.txt changes)

```bash
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

### 5. Run the server

```bash
python -m uvicorn app.main:app --reload
```

Open <http://127.0.0.1:8000/health> in a browser. You should see `{"status":"ok"}`.
Interactive API docs are at <http://127.0.0.1:8000/docs>. Press `Ctrl+C` to stop the server.
`--reload` restarts the server automatically when you save a code change.

### 6. Run the tests

In a second Git Bash window (go to the backend folder and activate the virtual environment
first, steps 1 and 3), or after stopping the server:

```bash
python -m pytest -v
```

Without a database you should see `1 passed` and the database tests listed as skipped.
With `DATABASE_URL` set (see below) they all run.

## Database

The tables live in PostgreSQL with the PostGIS extension. The app finds the database
through the `DATABASE_URL` environment variable:

```bash
cp .env.example .env          # then edit .env with your database's user, password and name
export DATABASE_URL="postgresql+psycopg://USER:PASSWORD@localhost:5432/DATABASE_NAME"
```

Create or update the tables by running the migrations (from the backend folder, with the
virtual environment active):

```bash
python -m alembic upgrade head      # bring the database up to the latest version
python -m alembic downgrade -1      # undo the most recent migration
python -m alembic current           # show which version the database is at
```

**Warning:** the tests wipe and rebuild the database in `DATABASE_URL`. Point it at a
separate test database, never one with data you want to keep.

### Loading the sample data

`data/sample/prototype.json` holds hand-made sample data for testing (not for
publication). To load it, run the migrations first, then:

```bash
python -m app.seed_sample ../data/sample/prototype.json
```

It prints how many of each thing were loaded. It is safe to run again: a second run updates
the same rows instead of adding copies.

### Rules built into the tables

- Years are signed whole numbers: BCE is negative, and year `0` is refused by the database.
- Every table holding historical content has required `source` and `licence` columns.
  User tables (`app_user`, `saved_item`, `note`) don't have them.
- `wikidata_id` must look like `Q123`.
- If you change `app/models.py`, add a migration too. A test fails if the two disagree.

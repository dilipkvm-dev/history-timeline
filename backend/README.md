# Backend

The API that the frontend talks to. It reads historical events from the database and sends
them to the browser (for example, "all events between 500 BCE and 100 CE in Europe").

- **Built with:** Python 3.12 + FastAPI.
- **Database:** PostgreSQL with the PostGIS extension for map/location data.
- **Tests:** pytest. All new backend code needs tests.
- **Configuration:** settings and secrets come from environment variables, never from code.
- **Status:** a minimal app with one endpoint, `GET /health`, which returns `{"status": "ok"}`.

## Layout

- `app/main.py`: the FastAPI app and its endpoints.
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

You should see `1 passed`.

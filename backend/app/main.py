"""History Timeline API."""

from fastapi import FastAPI

app = FastAPI(title="History Timeline API")


@app.get("/health")
def health() -> dict[str, str]:
    """Report that the API is running."""
    return {"status": "ok"}

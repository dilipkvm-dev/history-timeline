"""History Timeline API."""

from fastapi import FastAPI

from app.api import router

app = FastAPI(title="History Timeline API")
app.include_router(router)


@app.get("/health")
def health() -> dict[str, str]:
    """Report that the API is running."""
    return {"status": "ok"}

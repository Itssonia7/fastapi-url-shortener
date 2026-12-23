from fastapi import FastAPI

app = FastAPI(
    title="FastAPI URL Shortener",
    description="In-memory URL shortener API with click analytics.",
    version="0.1.0",
)

@app.get("/health")
async def health_check() -> dict[str, str]:
    return {"status": "ok"}


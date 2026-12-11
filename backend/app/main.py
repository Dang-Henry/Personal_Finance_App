from fastapi import FastAPI

app = FastAPI(title="Personal Finance App")


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}

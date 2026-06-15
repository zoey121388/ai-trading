from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.journal import router as journal_router
from app.api.routes import router

app = FastAPI(title="A-Share Short AI Lab", version="0.2.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://127.0.0.1:5173", "http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(router, prefix="/api")
app.include_router(journal_router, prefix="/api")


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}

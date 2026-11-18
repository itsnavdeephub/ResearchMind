import sys
import os

# Explicitly initialize torch cuda so PyTorch safely queries and handles NVML state at startup
try:
    import torch
    if torch.cuda.is_available():
        torch.cuda.init()
except Exception:
    pass

# Protect against [Errno 5] Input/output error if terminal disconnects or closes
class SafeStream:
    def __init__(self, stream):
        self._stream = stream

    def write(self, data):
        try:
            return self._stream.write(data)
        except OSError:
            pass

    def flush(self):
        try:
            return self._stream.flush()
        except OSError:
            pass

    def __getattr__(self, name):
        return getattr(self._stream, name)

if sys.stdout is not None:
    sys.stdout = SafeStream(sys.stdout)
if sys.stderr is not None:
    sys.stderr = SafeStream(sys.stderr)

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.config import settings
from backend.api.routes import router as research_router
from backend.api.upload import router as upload_router
from backend.api.manuscript_routes import router as manuscript_router
from backend.api.journal_routes import router as journal_router


app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description=(
        "Backend API for ResearchMind, "
        "a multi-agent GraphRAG research assistant."
    )
)


# --------------------------------------------------
# CORS
# --------------------------------------------------

app.add_middleware(
    CORSMiddleware,
    allow_origin_regex=r"^https?://.*",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# --------------------------------------------------
# Routers
# --------------------------------------------------

app.include_router(research_router)
app.include_router(upload_router)
app.include_router(manuscript_router)
app.include_router(journal_router)


# --------------------------------------------------
# Root endpoint
# --------------------------------------------------

@app.get("/")
async def root():

    return {
        "name": settings.app_name,
        "version": settings.app_version,
        "status": "running",
        "message": "ResearchMind backend is running."
    }

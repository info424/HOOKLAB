"""HOOKLAB API. Routes are added step by step; see CONTRACT.md for the full surface."""
import os

from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException as StarletteHTTPException

from . import store

app = FastAPI(title="HOOKLAB")
app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in os.getenv("CORS_ORIGINS", "http://localhost:3000").split(",") if o.strip()],
    allow_origin_regex=os.getenv("CORS_ORIGIN_REGEX", r"^https://hooklab(-[a-z0-9-]+)?\.vercel\.app$"),
    allow_methods=["*"],
    allow_headers=["*"],
)
store.install_demo()  # cache/demo -> data/demo on startup
app.mount("/media", StaticFiles(directory=store.DATA), name="media")


def err(status, code, msg):
    return JSONResponse(status_code=status, content={"error": {"code": code, "message": msg}})


# Keep every error in the contract shape, including FastAPI's own 404/422.
@app.exception_handler(StarletteHTTPException)
async def http_error(_, exc: StarletteHTTPException):
    if exc.status_code == 404:
        return err(404, "NOT_FOUND", "Resursa nu există.")
    return err(exc.status_code, "PIPELINE_FAILED", str(exc.detail))


@app.exception_handler(RequestValidationError)
async def validation_error(_, exc: RequestValidationError):
    return err(400, "BAD_AUDIO", "Cerere invalidă: lipsește fișierul sau un câmp are format greșit.")


@app.exception_handler(Exception)
async def unhandled_error(_, exc: Exception):
    return err(500, "PIPELINE_FAILED", "Eroare internă pe server.")


@app.get("/api/health")
def health():
    return {"status": "ok"}

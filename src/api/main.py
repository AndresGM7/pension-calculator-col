"""FastAPI application entry point."""
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles

from src.core.settings import get_settings
from src.api.routes import pension

settings = get_settings()

# En produccion, ocultar Swagger/ReDoc/OpenAPI para no exponer el contrato
# de la API a scrapers/competencia. En dev/staging mantenerlos.
_docs_url = "/docs" if not settings.is_production else None
_redoc_url = "/redoc" if not settings.is_production else None
_openapi_url = "/openapi.json" if not settings.is_production else None

app = FastAPI(
    title="Pension Calculator",
    description="Colombian pension calculator microservice. Ley 100/1993 + Ley 797/2003.",
    version="0.1.0",
    docs_url=_docs_url,
    redoc_url=_redoc_url,
    openapi_url=_openapi_url,
)

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_allowed_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Routes
app.include_router(pension.router, prefix="/api/v1/pension", tags=["pension"])


@app.get("/health")
async def health():
    """Health check endpoint."""
    return {"status": "ok", "version": "0.1.0"}


@app.api_route("/api/{ruta:path}", methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS", "HEAD"], include_in_schema=False)
async def api_no_encontrada(ruta: str) -> JSONResponse:
    return JSONResponse({"detail": "Not Found"}, status_code=404)


@app.get("/calculadora", include_in_schema=False)
async def calculadora() -> RedirectResponse:
    return RedirectResponse("/#calculadora", status_code=301)


LANDING_DIR = Path(__file__).resolve().parents[2] / "landing"
if LANDING_DIR.is_dir():
    app.mount("/", StaticFiles(directory=LANDING_DIR, html=True), name="landing")

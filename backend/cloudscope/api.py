"""API somente leitura e frontend local na mesma origem."""

import os
from datetime import date
from pathlib import Path
from typing import Annotated

import duckdb
from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from . import __version__
from .analytics import dashboard
from .formats import DataError

ROOT = Path(__file__).resolve().parents[2]


def create_app(store: Path | None = None, frontend: Path | None = None, instance_id: str = "standalone") -> FastAPI:
    data_store = store if store is not None else Path(os.environ.get("CLOUDSCOPE_STORE", ROOT / "data/demo/store"))
    app = FastAPI(title="CloudScope API", version=__version__, docs_url="/api/docs", redoc_url=None,
                  openapi_url="/api/openapi.json")

    @app.middleware("http")
    async def local_headers(request: Request, call_next):
        # Loopback não substitui autenticação: recusa hosts arbitrários e DNS rebinding.
        if request.url.hostname not in ("127.0.0.1", "localhost", "testserver"):
            return JSONResponse({"detail": "Acesso restrito ao computador local."}, status_code=400)
        response = await call_next(request)
        if request.url.path.startswith("/api/"):
            response.headers["Cache-Control"] = "no-store"
        response.headers["X-Content-Type-Options"] = "nosniff"
        return response

    @app.get("/api/health")
    def health():
        return {"status": "ok", "application": "CloudScope", "version": __version__, "instance_id": instance_id}

    @app.get("/api/dashboard")
    def get_dashboard(
        date_from: date | None = None, date_to: date | None = None,
        service: Annotated[str | None, Query(max_length=300)] = None,
        region: Annotated[str | None, Query(max_length=100)] = None,
        compartment: Annotated[str | None, Query(max_length=500)] = None,
        currency: Annotated[str | None, Query(pattern=r"^[A-Z]{3}$")] = None,
        q: Annotated[str, Query(max_length=200)] = "",
        page: Annotated[int, Query(ge=1)] = 1,
        page_size: Annotated[int, Query(ge=1, le=100)] = 10,
    ):
        try:
            return dashboard(data_store, date_from=date_from, date_to=date_to, service=service,
                             region=region, compartment=compartment, currency=currency,
                             q=q, page=page, page_size=page_size)
        except DataError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        except (OSError, ValueError, duckdb.Error) as exc:
            # Não vazar caminho privado ou conteúdo do relatório em uma resposta HTTP.
            raise HTTPException(status_code=503, detail="Base local indisponível. Confira a importação e os arquivos da base.") from exc

    static = frontend if frontend is not None else ROOT / "frontend/dist"
    if static.is_dir():
        app.mount("/", StaticFiles(directory=static, html=True), name="frontend")
    return app


app = create_app()

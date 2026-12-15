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
from .inventory import account_for_cost_store, inventory_dashboard
from .databases import database_dashboard, workspace_account
from .backups import backup_dashboard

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

    @app.get("/api/inventory")
    def get_inventory(
        resource_type: Annotated[str | None, Query(pattern=r"^(Instance|Volume|BootVolume)$")] = None,
        region: Annotated[str | None, Query(max_length=64)] = None,
        compartment: Annotated[str | None, Query(max_length=512)] = None,
        state: Annotated[str | None, Query(max_length=80)] = None,
        q: Annotated[str, Query(max_length=200)] = "",
        page: Annotated[int, Query(ge=1)] = 1,
        page_size: Annotated[int, Query(ge=1, le=100)] = 20,
    ):
        try:
            return inventory_dashboard(data_store.parent / "inventory", expected_account_hash=account_for_cost_store(data_store),
                resource_type=resource_type, region=region, compartment=compartment, state=state, q=q, page=page, page_size=page_size)
        except DataError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        except (OSError, ValueError, KeyError, TypeError, duckdb.Error) as exc:
            raise HTTPException(status_code=503, detail="Inventário local indisponível. Confira a coleta e os arquivos da base.") from exc

    @app.get("/api/databases")
    def get_databases(
        classification: Annotated[str | None, Query(pattern=r"^(CDB|PDB|AUTONOMOUS|NON_CDB|UNKNOWN)$")] = None,
        detail_status: Annotated[str | None, Query(pattern=r"^(passed|failed)$")] = None,
        region: Annotated[str | None, Query(max_length=64)] = None,
        compartment: Annotated[str | None, Query(max_length=512)] = None,
        container: Annotated[str | None, Query(max_length=512)] = None,
        state: Annotated[str | None, Query(max_length=80)] = None,
        q: Annotated[str, Query(max_length=200)] = "",
        page: Annotated[int, Query(ge=1)] = 1,
        page_size: Annotated[int, Query(ge=1, le=100)] = 20,
    ):
        try:
            return database_dashboard(data_store.parent / "databases", expected_account=workspace_account(data_store),
                classification=classification, region=region, compartment=compartment, container=container, state=state, detail_status=detail_status, q=q, page=page, page_size=page_size)
        except DataError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        except (OSError, ValueError, KeyError, TypeError, duckdb.Error) as exc:
            raise HTTPException(status_code=503, detail="Inventário de bancos indisponível. Confira a coleta e o diagnóstico local.") from exc

    @app.get('/api/backups')
    def get_backups(
        resource_type: Annotated[str|None,Query(pattern=r'^(Database|PluggableDatabase|AutonomousDatabase|AutonomousContainerDatabase)$')]=None,
        region: Annotated[str|None,Query(max_length=64)]=None,
        compartment: Annotated[str|None,Query(max_length=512)]=None,
        basis: Annotated[str|None,Query(pattern=r'^(direct|inherited|parent_unknown|container_context)$')]=None,
        auto: Annotated[str|None,Query(pattern=r'^(enabled|disabled|unknown)$')]=None,
        state: Annotated[str|None,Query(max_length=80)]=None,
        resource_id: Annotated[str|None,Query(max_length=512)]=None,
        q: Annotated[str,Query(max_length=200)]='',
        page: Annotated[int,Query(ge=1)]=1,
        page_size: Annotated[int,Query(ge=1,le=100)]=20,
    ):
        try:
            return backup_dashboard(data_store.parent/'backups',expected_account=workspace_account(data_store),resource_type=resource_type,
                region=region,compartment=compartment,basis=basis,auto=auto,state=state,resource_id=resource_id,q=q,page=page,page_size=page_size)
        except DataError as exc:raise HTTPException(status_code=422,detail=str(exc)) from exc
        except (OSError,ValueError,KeyError,TypeError,duckdb.Error) as exc:
            raise HTTPException(status_code=503,detail='Metadados de proteção indisponíveis. Confira a coleta e o diagnóstico local.') from exc

    static = frontend if frontend is not None else ROOT / "frontend/dist"
    if static.is_dir():
        app.mount("/", StaticFiles(directory=static, html=True), name="frontend")
    return app


app = create_app()

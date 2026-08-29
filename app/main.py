"""FastAPI 应用：mini-chat2bi 后端接口。"""
from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI

from . import audit, cache, db, semantic_layer, service
from .config import DB_PATH
from .schemas import QueryRequest


def create_app(db_path: str | None = None, cache_store: cache.TTLCache | None = None) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI):
        conn = db.init_db(db_path)
        app.state.conn = conn
        app.state.cache = cache_store if cache_store is not None else cache.TTLCache()
        yield
        conn.close()

    app = FastAPI(title="mini-chat2bi", version="1.0.0", lifespan=lifespan)

    @app.post("/api/query")
    def query(req: QueryRequest):
        return service.handle_query(
            req.question, req.user, req.answers,
            app.state.conn, app.state.cache,
        )

    @app.post("/api/query/clarify")
    def clarify(req: QueryRequest):
        return service.handle_query(
            req.question, req.user, req.answers,
            app.state.conn, app.state.cache,
        )

    @app.get("/api/schema")
    def schema():
        return {
            "tables": [
                {"name": t.name, "aliases": list(t.aliases), "description": t.description}
                for t in semantic_layer.TABLES.values()
            ],
            "fields": [
                {
                    "name": f.name, "table": f.table, "aliases": list(f.aliases),
                    "type": f.type, "aggregation": f.aggregation,
                    "sensitive": f.sensitive, "enum_values": list(f.enum_values),
                    "description": f.description,
                }
                for f in semantic_layer.FIELDS.values()
            ],
        }

    @app.get("/api/audit")
    def list_audit(limit: int = 100):
        return {"logs": audit.list_logs(app.state.conn, limit)}

    @app.get("/api/health")
    def health():
        return {"status": "ok"}

    return app


app = create_app()

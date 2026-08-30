"""FastAPI 应用：mini-chat2bi 后端接口 + 静态前端。"""
from __future__ import annotations

import csv
import io
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles

from . import audit, cache, db, semantic_layer, service
from .config import DB_PATH
from .schemas import QueryRequest

STATIC_DIR = Path(__file__).resolve().parent.parent / "static"


def create_app(db_path: str | None = None, cache_store: cache.TTLCache | None = None) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI):
        conn = db.init_db(db_path)
        app.state.conn = conn
        app.state.cache = cache_store if cache_store is not None else cache.TTLCache()
        yield
        conn.close()

    app = FastAPI(title="mini-chat2bi", version="1.0.0", lifespan=lifespan)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # ---- API ----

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

    @app.post("/api/export/csv")
    def export_csv(req: QueryRequest):
        """执行查询并把结果导出为 CSV（5.3 要求）。"""
        resp = service.handle_query(
            req.question, req.user, req.answers,
            app.state.conn, cache_store=None,  # 导出绕过缓存
        )
        if resp.get("status") != "success":
            raise HTTPException(status_code=400, detail=resp.get("reason") or resp.get("message"))
        rows = resp.get("data", [])
        if not rows:
            raise HTTPException(status_code=400, detail="查询无结果，无法导出")
        columns = resp.get("columns") or list(rows[0].keys())
        buf = io.StringIO()
        writer = csv.DictWriter(buf, fieldnames=columns, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)
        buf.seek(0)
        filename = "chat2bi_result.csv"
        return StreamingResponse(
            buf,
            media_type="text/csv; charset=utf-8-sig",
            headers={"Content-Disposition": f'attachment; filename="{filename}"'},
        )

    # ---- 静态前端（非 /api 的 GET 全部落到 dist）----
    if STATIC_DIR.is_dir():
        app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

        @app.get("/")
        async def index():
            return FileResponse(str(STATIC_DIR / "index.html"))

    return app


app = create_app()

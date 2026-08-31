"""请求/响应 Pydantic 模型。"""
from __future__ import annotations

from pydantic import BaseModel, Field


class QueryRequest(BaseModel):
    question: str = Field(..., description="自然语言问句")
    user: str = Field(default="anonymous", description="查询用户，用于审计与敏感字段权限")
    answers: dict | None = Field(
        default=None,
        description="澄清答案，形如 {\"销售额\": \"gmv\", \"最近\": \"7\"}",
    )

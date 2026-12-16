from __future__ import annotations
from datetime import date
from typing import Any, Literal, Optional
from pydantic import BaseModel, Field, field_validator

class Filters(BaseModel):
    start: Optional[date] = None; end: Optional[date] = None
    regions: Optional[list[str]] = None; categories: Optional[list[str]] = None; channels: Optional[list[str]] = None
    @field_validator("end")
    @classmethod
    def _order(cls, v, info):
        s = info.data.get("start")
        if v and s and v < s: raise ValueError("end must be on or after start")
        return v

class SQLRequest(BaseModel):
    sql: str = Field(min_length=6, max_length=4000)
    limit: int = Field(200, ge=1, le=1000)

class AskRequest(BaseModel):
    question: str = Field(min_length=3, max_length=500)
    dataset_id: str = "default"

class WorkflowRequest(BaseModel):
    dataset_id: str = "default"; auto_approve: bool = False; approvals: dict[str, bool] = {}
    report_types: list[str] = []; report_formats: list[Literal["pdf", "excel"]] = ["pdf", "excel"]; persist_cleaned: bool = False

class ReportRequest(BaseModel):
    report_type: str = "executive_summary"; dataset_id: str = "default"; filters: Filters = Filters()

class Message(BaseModel):
    message: str; detail: Any = None

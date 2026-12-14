"""Маршруты REST API экспертной системы (подключаются в api.py)."""

from typing import Any, Dict, List

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from ..db import repository as repo
from .engine import result_to_dict
from .integration import analyze, eps_from_settings
from .rules import get_rules

PREFIX = "/api/v1"


def build_router(get_session) -> APIRouter:
    """Создать маршрутизатор; get_session — зависимость, выдающая сессию БД."""
    router = APIRouter(prefix=PREFIX, tags=["expert"])

    @router.post("/matrices/{matrix_id}/expert",
                 summary="Рекомендации экспертной системы по сохранённой матрице")
    def expert(matrix_id: int, session: Session = Depends(get_session)) -> Dict[str, Any]:
        try:
            record = repo.get_matrix(session, matrix_id)
        except LookupError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        eps = eps_from_settings(repo, session)
        out = result_to_dict(analyze(repo.matrix_data(record), get_rules(), eps))
        out["matrix"] = record.name
        return out

    @router.get("/expert/rules", summary="База правил экспертной системы")
    def rules() -> List[Dict[str, Any]]:
        return get_rules()

    return router

from fastapi import APIRouter, Body, HTTPException, Request
from sqlalchemy.exc import SQLAlchemyError
import json

from config import settings
from db import call_stored_proc, call_stored_proc_table_vars
from routers.auth import _require_auth

router = APIRouter(prefix="/winner", tags=["winner"])

def _get_proc(proc_name: str | None, detail: str) -> str:
    if not proc_name:
        raise HTTPException(status_code=500, detail=detail)
    return proc_name

def _call_proc(proc_name: str, params: dict[str, object] | None = None) -> list[dict]:
    try:
        return call_stored_proc(proc_name, params)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except SQLAlchemyError as exc:
        raise HTTPException(status_code=500, detail="Database error") from exc

def _get_payload(request: Request, payload: dict[str, object] | None) -> dict[str, object]:
    if payload is not None:
        if not payload:
            raise HTTPException(status_code=400, detail="Payload cannot be empty")
        return payload

    params = dict(request.query_params)
    if not params:
        raise HTTPException(status_code=400, detail="Payload is required")
    return params

@router.get("/by-banking/{banking_id}/{date}")
def get_winner(banking_id: str, date: str, request: Request) -> dict:
    _require_auth(request)
    proc_name = _get_proc(
        settings.winner_by_banking_id,
        "Winner stored procedure not configured"
    )
    params = dict(request.query_params)
    params.setdefault("banking_id", banking_id)
    params.setdefault("date", date)
    rows = _call_proc(proc_name, params)
    return {"items": rows}


@router.get("/by-banking-last-7-days/{banking_id}/{date}")
def get_winner_by_banking_last_7_days(banking_id: str, date: str, request: Request) -> dict:
    _require_auth(request)
    proc_name = _get_proc(
        settings.winner_by_banking_last_7_days,
        "Winner stored procedure not configured"
    )
    params = dict(request.query_params)
    params.setdefault("banking_id", banking_id)
    params.setdefault("date", date)
    rows = _call_proc(proc_name, params)
    return {"items": rows}


@router.get("/by-branch/{branch_id}/{date}")
def get_winner(branch_id: str, date: str, request: Request) -> dict:
    _require_auth(request)
    proc_name = _get_proc(
        settings.winner_by_branch_id,
        "Winner stored procedure not configured"
    )
    params = dict(request.query_params)
    params.setdefault("branch_id", branch_id)
    params.setdefault("date", date)
    rows = _call_proc(proc_name, params)
    return {"items": rows}

@router.post("")
def create_winner(
    request: Request,
    payload: dict[str, object] | None = Body(default=None),
) -> dict:
    _require_auth(request)
    proc_name = _get_proc(
        settings.winner_create,
        "Winner creation stored procedure not configured"
    )
    params = dict(_get_payload(request, payload))
    is_reventado = params.get("is_reventado", False)
    if payload is None and isinstance(is_reventado, str):
        # Query parameters arrive as strings; pass a boolean to SQL Server BIT.
        boolean_values = {"true": True, "false": False, "1": True, "0": False}
        is_reventado = boolean_values.get(is_reventado.lower())
    if not isinstance(is_reventado, bool):
        raise HTTPException(status_code=400, detail="is_reventado must be a boolean")
    params["is_reventado"] = is_reventado
    rows = _call_proc(proc_name, params)
    return {"items": rows}

@router.post("/pay")
def pay_winner(
    request: Request,
    payload: dict[str, object] | None = Body(default=None),
) -> dict:
    _require_auth(request)

    proc_name = _get_proc(
        settings.winner_pay,
        "Winner payment stored procedure not configured"
    )
    params = _get_payload(request, payload)
    rows = _call_proc(proc_name, params)
    return {"items": rows}

@router.get("/by-serial/{branch_id}/{serial}")
def get_winner_by_serial(request: Request, branch_id: int, serial: str) -> dict:
    _require_auth(request)
    proc_name = settings.winner_by_serial
    if not proc_name:
        raise HTTPException(status_code=500, detail="Tickets by serial stored procedure not configured")

    try:
        results = call_stored_proc(
            proc_name,
            {"serial": serial, "branch_id": branch_id},
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except SQLAlchemyError as exc:
        raise HTTPException(status_code=500, detail="Database error") from exc

    if not results:
        raise HTTPException(status_code=404, detail="Ticket not found")
    return {"items": results}

@router.get("/filtered")
def get_filtered_winner(date_from: str, date_to: str, branches: str, draw_schedules: str, request: Request) -> dict:
    _require_auth(request)
    proc_name = _get_proc(settings.winner_filtered, "Filtered winner stored procedure not configured")
    params = {
        "date_from": date_from,
        "date_to": date_to
    }
    branches_list = [(int(x),) for x in branches.split(",")]
    draw_schedules_list = [(int(x),) for x in draw_schedules.split(",")]
    table_params = [
        {
            "param": "branches",
            "type": "dbo.id_list",
            "columns": ["id"],
            "rows": branches_list
        },
        {
            "param": "draw_schedules",
            "type": "dbo.id_list",
            "columns": ["id"],
            "rows": draw_schedules_list
        }
    ]
    rows = call_stored_proc_table_vars(proc_name, params, table_params)
    return {"items": rows}

@router.get("/by-schedule/{schedule_id}/{date}")
def get_winner_ticket_by_schedule(schedule_id: int, date: str, request: Request) -> dict:
    _require_auth(request)
    proc_name = _get_proc(settings.winner_ticket_by_schedule, "Winner ticket by schedule stored procedure not configured")
    params = {
        "schedule_id": schedule_id,
        "date": date
    }
    rows = call_stored_proc(proc_name, params)
    return {"items": rows}

@router.get(f"/ticket/filtered")
def get_filtered_ticket(date_from: str, date_to: str, draw_schedules: str, request: Request) -> dict:
    _require_auth(request)
    proc_name = _get_proc(settings.winner_ticket_filtered, "Filtered winner ticket stored procedure not configured")
    params = {
        "date_from": date_from,
        "date_to": date_to
    }
    draw_schedules_list = [(int(x),) for x in draw_schedules.split(",")]
    table_params = [
        {
            "param": "draw_schedules",
            "type": "dbo.id_list",
            "columns": ["id"],
            "rows": draw_schedules_list
        }
    ]
    rows = call_stored_proc_table_vars(proc_name, params, table_params)
    return {"items": rows}


@router.delete("/{id}")
def delete_winner(id: int, request: Request) -> dict:
    _require_auth(request)
    proc_name = _get_proc(settings.winner_delete, "Delete winner stored procedure not configured")
    rows = call_stored_proc(proc_name, {"winner_id": id})
    return {"items": rows}

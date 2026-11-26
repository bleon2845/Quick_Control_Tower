"""Traduce HTTP al caso de uso. No calcula ni llama a Mintsoft."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query

from api.app.dependencies import require_page_access
from qct.modules.warehouse.application.queries.get_receiving_board import GetReceivingBoard
from qct.modules.warehouse.application.queries.get_receiving_dashboard import GetReceivingDashboard
from qct.modules.warehouse.application.queries.list_open_asn import ListOpenAsn
from qct.modules.warehouse.interface.schemas import OpenAsnLineOut, ReceivingBoardOut, ReceivingDashboardOut
from qct.modules.warehouse.wiring import (
    get_receiving_board_handler,
    get_receiving_dashboard_handler,
    list_open_asn_handler,
)

router = APIRouter(
    prefix="/warehouse",
    tags=["warehouse"],
    dependencies=[Depends(require_page_access("warehouse"))],
)


@router.get("/receiving/dashboard", response_model=ReceivingDashboardOut)
def get_receiving_dashboard(
    client_id: int | None = Query(default=None),
    limit: int = Query(default=2000, ge=1, le=2000),
    handler=Depends(get_receiving_dashboard_handler),
) -> ReceivingDashboardOut:
    return ReceivingDashboardOut.from_dashboard(handler(GetReceivingDashboard(client_id=client_id, limit=limit)))


@router.get("/receiving", response_model=ReceivingBoardOut)
def get_receiving_board(
    client_id: int | None = Query(default=None),
    limit: int = Query(default=2000, ge=1, le=2000),
    handler=Depends(get_receiving_board_handler),
) -> ReceivingBoardOut:
    return ReceivingBoardOut.from_board(handler(GetReceivingBoard(client_id=client_id, limit=limit)))


@router.get("/asn-open", response_model=list[OpenAsnLineOut])
def list_open_asn(
    client_id: int | None = Query(default=None),
    limit: int = Query(default=500, ge=1, le=2000),
    handler=Depends(list_open_asn_handler),
) -> list[OpenAsnLineOut]:
    rows = handler(ListOpenAsn(client_id=client_id, limit=limit))
    return [OpenAsnLineOut.from_view(row) for row in rows]

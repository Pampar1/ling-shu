"""灵枢 - 工单路由"""
from typing import Optional
from fastapi import APIRouter, HTTPException, Query, Depends

from ..deps import get_current_user, require_role
from ..models import TicketCreate, TicketUpdate, TicketOut, PaginatedTickets, TicketStatus, TicketPriority
from ..database import db

router = APIRouter(prefix="/tickets", tags=["工单管理"])


@router.post("", response_model=TicketOut, status_code=201)
def create_ticket(data: TicketCreate, user: dict = Depends(get_current_user)):
    try:
        return db.create_ticket(data, user_id=user["id"])
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.get("", response_model=PaginatedTickets)
def list_tickets(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    status: Optional[TicketStatus] = None,
    priority: Optional[TicketPriority] = None,
    category_id: Optional[int] = None,
    user: dict = Depends(get_current_user),
):
    user_id = None
    if user["role"] == "user":
        user_id = user["id"]

    items, total = db.list_tickets(page, page_size, status, priority, category_id, user_id=user_id)
    return PaginatedTickets(
        items=[TicketOut(**t) for t in items],
        total=total,
        page=page,
        page_size=page_size,
        total_pages=(total + page_size - 1) // page_size,
    )


@router.get("/{ticket_id}", response_model=TicketOut)
def get_ticket(ticket_id: int, user: dict = Depends(get_current_user)):
    ticket = db.get_ticket(ticket_id)
    if not ticket:
        raise HTTPException(status_code=404, detail="工单不存在")
    if user["role"] == "user" and ticket.get("user_id") != user["id"]:
        raise HTTPException(status_code=403, detail="无权查看此工单")
    return ticket


@router.put("/{ticket_id}", response_model=TicketOut)
def update_ticket(
    ticket_id: int,
    data: TicketUpdate,
    user: dict = Depends(require_role("agent")),
):
    try:
        ticket = db.update_ticket(ticket_id, data)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    if not ticket:
        raise HTTPException(status_code=404, detail="工单不存在")
    return ticket


@router.delete("/{ticket_id}", status_code=204)
def delete_ticket(ticket_id: int, _=Depends(require_role("admin"))):
    if not db.delete_ticket(ticket_id):
        raise HTTPException(status_code=404, detail="工单不存在")

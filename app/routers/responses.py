"""灵枢 - 快捷回复路由"""
from typing import Optional
from fastapi import APIRouter, HTTPException, Query, Depends

from ..deps import get_current_user, require_role
from ..models import QuickResponseCreate, QuickResponseUpdate, QuickResponseOut
from ..database import db

router = APIRouter(prefix="/responses", tags=["快捷回复"])


@router.post("", response_model=QuickResponseOut, status_code=201)
def create_response(data: QuickResponseCreate, _=Depends(require_role("agent"))):
    try:
        return db.create_response(data)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.get("", response_model=list[QuickResponseOut])
def list_responses(category_id: Optional[int] = Query(None), _=Depends(get_current_user)):
    return db.list_responses(category_id)


@router.put("/{response_id}", response_model=QuickResponseOut)
def update_response(response_id: int, data: QuickResponseUpdate, _=Depends(require_role("agent"))):
    try:
        resp = db.update_response(response_id, data)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    if not resp:
        raise HTTPException(status_code=404, detail="快捷回复不存在")
    return resp


@router.delete("/{response_id}", status_code=204)
def delete_response(response_id: int, _=Depends(require_role("admin"))):
    if not db.delete_response(response_id):
        raise HTTPException(status_code=404, detail="快捷回复不存在")

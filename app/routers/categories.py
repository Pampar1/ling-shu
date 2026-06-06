"""灵枢 - 分类路由"""
from fastapi import APIRouter, HTTPException, Depends

from ..deps import get_current_user, require_role
from ..models import CategoryCreate, CategoryUpdate, CategoryOut
from ..database import db

router = APIRouter(prefix="/categories", tags=["分类管理"])


@router.post("", response_model=CategoryOut, status_code=201)
def create_category(data: CategoryCreate, _=Depends(require_role("agent"))):
    return db.create_category(data)


@router.get("", response_model=list[CategoryOut])
def list_categories(_=Depends(get_current_user)):
    return db.list_categories()


@router.put("/{category_id}", response_model=CategoryOut)
def update_category(category_id: int, data: CategoryUpdate, _=Depends(require_role("agent"))):
    cat = db.update_category(category_id, data)
    if not cat:
        raise HTTPException(status_code=404, detail="分类不存在")
    return cat


@router.delete("/{category_id}", status_code=204)
def delete_category(category_id: int, _=Depends(require_role("admin"))):
    try:
        if not db.delete_category(category_id):
            raise HTTPException(status_code=404, detail="分类不存在")
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

"""灵枢 - 知识库路由"""
from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel, Field

from ..deps import get_current_user, require_role
from ..services.rag import kb

router = APIRouter(prefix="/knowledge", tags=["知识库"])


class DocumentCreate(BaseModel):
    title: str = Field(..., min_length=1, max_length=200)
    content: str = Field(..., min_length=1)


class DocumentUpdate(BaseModel):
    title: str = Field(..., min_length=1, max_length=200)
    content: str = Field(..., min_length=1)


class SearchQuery(BaseModel):
    query: str = Field(..., min_length=1)
    top_k: int = Field(3, ge=1, le=10)


@router.post("/documents", status_code=201)
def add_document(data: DocumentCreate, _=Depends(require_role("agent"))):
    """上传知识文档（自动切片 + 关键词索引）"""
    doc_id = kb.new_doc_id()
    chunks = kb.add_document(doc_id, data.title, data.content)
    return {"doc_id": doc_id, "title": data.title, "chunks": chunks, "message": "文档已添加"}


@router.get("/documents")
def list_documents(_=Depends(get_current_user)):
    return kb.list_documents()


@router.get("/documents/{doc_id}")
def get_document(doc_id: str, _=Depends(get_current_user)):
    doc = kb.get_document(doc_id)
    if doc is None:
        raise HTTPException(status_code=404, detail="文档不存在")
    return doc


@router.put("/documents/{doc_id}")
def update_document(doc_id: str, data: DocumentUpdate, _=Depends(require_role("agent"))):
    if not kb.update_document(doc_id, data.title, data.content):
        raise HTTPException(status_code=404, detail="文档不存在")
    return {"doc_id": doc_id, "title": data.title, "message": "文档已更新"}


@router.delete("/documents/{doc_id}")
def delete_document(doc_id: str, _=Depends(require_role("admin"))):
    if not kb.delete_document(doc_id):
        raise HTTPException(status_code=404, detail="文档不存在")
    return {"message": "文档已删除"}


@router.post("/search")
def search_knowledge(data: SearchQuery, _=Depends(get_current_user)):
    """关键词搜索知识库"""
    results = kb.search(data.query, data.top_k)
    return {"query": data.query, "results": results}

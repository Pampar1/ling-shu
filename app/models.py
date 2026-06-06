"""灵枢 - 数据模型定义"""
from datetime import datetime
from enum import Enum
from typing import Optional
from pydantic import BaseModel, Field


class TicketStatus(str, Enum):
    open = "open"
    processing = "processing"
    resolved = "resolved"
    closed = "closed"


class TicketPriority(str, Enum):
    low = "low"
    medium = "medium"
    high = "high"
    urgent = "urgent"


# ─── Request Schemas ───

class TicketCreate(BaseModel):
    title: str = Field(..., min_length=1, max_length=200, description="问题标题")
    content: str = Field(..., min_length=1, description="问题描述")
    priority: TicketPriority = TicketPriority.medium
    category_id: Optional[int] = None
    contact: str = Field(default="", description="用户联系方式")


class TicketUpdate(BaseModel):
    title: Optional[str] = None
    content: Optional[str] = None
    status: Optional[TicketStatus] = None
    priority: Optional[TicketPriority] = None
    category_id: Optional[int] = None
    contact: Optional[str] = None


class CategoryCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=50)
    description: str = ""


class CategoryUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None


class QuickResponseCreate(BaseModel):
    title: str = Field(..., min_length=1, max_length=100)
    content: str = Field(..., min_length=1)
    category_id: Optional[int] = None


class QuickResponseUpdate(BaseModel):
    title: Optional[str] = None
    content: Optional[str] = None
    category_id: Optional[int] = None


# ─── Response Schemas ───

class TicketOut(BaseModel):
    id: int
    title: str
    content: str
    status: TicketStatus
    priority: TicketPriority
    category_id: Optional[int]
    contact: str
    user_id: Optional[int] = None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class CategoryOut(BaseModel):
    id: int
    name: str
    description: str

    model_config = {"from_attributes": True}


class QuickResponseOut(BaseModel):
    id: int
    title: str
    content: str
    category_id: Optional[int]

    model_config = {"from_attributes": True}


class PaginatedTickets(BaseModel):
    items: list[TicketOut]
    total: int
    page: int
    page_size: int
    total_pages: int

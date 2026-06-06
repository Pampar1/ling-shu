"""灵枢 - 内存存储层 + JSON 持久化"""
import json
from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import Optional

from .json_store import JsonStore
from .models import (
    TicketCreate, TicketUpdate, TicketStatus, TicketPriority,
    CategoryCreate, CategoryUpdate,
    QuickResponseCreate, QuickResponseUpdate,
)

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
DATA_DIR.mkdir(parents=True, exist_ok=True)

TABLE_KEYS = {
    "tickets": "ticket",
    "categories": "category",
    "responses": "response",
}


def _json_path(name: str) -> Path:
    return DATA_DIR / f"{name}.json"


def _serialize(obj):
    if isinstance(obj, datetime):
        return obj.isoformat(sep=" ", timespec="seconds")
    if isinstance(obj, Enum):
        return obj.value
    if isinstance(obj, dict):
        return {k: _serialize(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_serialize(v) for v in obj]
    return obj


def _deserialize(obj):
    if isinstance(obj, str) and " " in obj and len(obj) == 19:
        try:
            return datetime.strptime(obj, "%Y-%m-%d %H:%M:%S")
        except ValueError:
            pass
    if isinstance(obj, dict):
        return {k: _deserialize(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_deserialize(v) for v in obj]
    return obj


class MemoryDB:
    """持久化内存数据库，写入时自动保存到 JSON"""

    def __init__(self):
        self._stores = {name: JsonStore(_json_path(name)) for name in TABLE_KEYS}
        self._tickets: dict[int, dict] = {}
        self._categories: dict[int, dict] = {}
        self._responses: dict[int, dict] = {}
        self._next_id = {"ticket": 1, "category": 1, "response": 1}
        self._load_all()
        if not self._categories:
            self._seed_categories()
            self._save("categories", immediate=True)

    def _seed_categories(self):
        defaults = [
            ("账号问题", "登录、注册、密码相关"),
            ("订单问题", "下单、支付、退款相关"),
            ("产品咨询", "产品功能、使用问题"),
            ("投诉建议", "投诉与反馈"),
        ]
        for name, desc in defaults:
            self._categories[self._next_id["category"]] = {
                "id": self._next_id["category"],
                "name": name,
                "description": desc,
            }
            self._next_id["category"] += 1

    def _save(self, name: str, *, immediate: bool = False):
        data = getattr(self, f"_{name}")
        key = TABLE_KEYS[name]
        payload = {
            "items": _serialize(data),
            "next_id": self._next_id[key],
        }
        self._stores[name].save(payload, immediate=immediate)

    def _load(self, name: str) -> dict:
        raw = self._stores[name].load()
        if raw and "items" in raw:
            return _deserialize(raw["items"])
        return {}

    def _load_all(self):
        self._tickets = self._load("tickets")
        self._categories = self._load("categories")
        self._responses = self._load("responses")

        for name, key in TABLE_KEYS.items():
            raw = self._stores[name].load()
            if raw:
                nid = raw.get("next_id", 1)
                items = getattr(self, f"_{name}")
                max_id = max((int(k) for k in items.keys()), default=0)
                self._next_id[key] = max(max_id + 1, nid)
            else:
                self._next_id[key] = 1

    def flush(self):
        for name in TABLE_KEYS:
            self._save(name, immediate=True)

    # ── Ticket CRUD ──

    def create_ticket(self, data: TicketCreate, user_id: Optional[int] = None) -> dict:
        if data.category_id is not None and data.category_id not in self._categories:
            raise ValueError("分类不存在")

        now = datetime.now()
        ticket = {
            "id": self._next_id["ticket"],
            "title": data.title,
            "content": data.content,
            "status": TicketStatus.open,
            "priority": data.priority,
            "category_id": data.category_id,
            "contact": data.contact,
            "user_id": user_id,
            "created_at": now,
            "updated_at": now,
        }
        self._tickets[ticket["id"]] = ticket
        self._next_id["ticket"] += 1
        self._save("tickets")
        return ticket

    def get_ticket(self, ticket_id: int) -> Optional[dict]:
        return self._tickets.get(ticket_id)

    def list_tickets(
        self,
        page: int = 1,
        page_size: int = 20,
        status: Optional[TicketStatus] = None,
        priority: Optional[TicketPriority] = None,
        category_id: Optional[int] = None,
        user_id: Optional[int] = None,
    ) -> tuple[list[dict], int]:
        items = list(self._tickets.values())

        if status:
            items = [t for t in items if t["status"] == status]
        if priority:
            items = [t for t in items if t["priority"] == priority]
        if category_id:
            items = [t for t in items if t["category_id"] == category_id]
        if user_id is not None:
            items = [t for t in items if t.get("user_id") == user_id]

        items.sort(key=lambda t: t["updated_at"], reverse=True)
        total = len(items)
        start = (page - 1) * page_size
        return items[start: start + page_size], total

    def update_ticket(self, ticket_id: int, data: TicketUpdate) -> Optional[dict]:
        ticket = self._tickets.get(ticket_id)
        if not ticket:
            return None

        update_data = data.model_dump(exclude_unset=True)
        if update_data.get("category_id") is not None:
            if update_data["category_id"] not in self._categories:
                raise ValueError("分类不存在")

        for key, value in update_data.items():
            if value is not None:
                ticket[key] = value
        ticket["updated_at"] = datetime.now()
        self._save("tickets")
        return ticket

    def delete_ticket(self, ticket_id: int) -> bool:
        if ticket_id in self._tickets:
            del self._tickets[ticket_id]
            self._save("tickets")
            return True
        return False

    def count_tickets_by_category(self, category_id: int) -> int:
        return sum(1 for t in self._tickets.values() if t.get("category_id") == category_id)

    # ── Category CRUD ──

    def create_category(self, data: CategoryCreate) -> dict:
        cat = {
            "id": self._next_id["category"],
            "name": data.name,
            "description": data.description,
        }
        self._categories[cat["id"]] = cat
        self._next_id["category"] += 1
        self._save("categories")
        return cat

    def list_categories(self) -> list[dict]:
        return list(self._categories.values())

    def update_category(self, cat_id: int, data: CategoryUpdate) -> Optional[dict]:
        cat = self._categories.get(cat_id)
        if not cat:
            return None
        update_data = data.model_dump(exclude_unset=True)
        for key, value in update_data.items():
            if value is not None:
                cat[key] = value
        self._save("categories")
        return cat

    def delete_category(self, cat_id: int) -> bool:
        if cat_id not in self._categories:
            return False
        if self.count_tickets_by_category(cat_id) > 0:
            raise ValueError("该分类下仍有关联工单，无法删除")
        del self._categories[cat_id]
        self._save("categories")
        return True

    # ── QuickResponse CRUD ──

    def create_response(self, data: QuickResponseCreate) -> dict:
        if data.category_id is not None and data.category_id not in self._categories:
            raise ValueError("分类不存在")
        resp = {
            "id": self._next_id["response"],
            "title": data.title,
            "content": data.content,
            "category_id": data.category_id,
        }
        self._responses[resp["id"]] = resp
        self._next_id["response"] += 1
        self._save("responses")
        return resp

    def list_responses(self, category_id: Optional[int] = None) -> list[dict]:
        items = list(self._responses.values())
        if category_id:
            items = [r for r in items if r["category_id"] == category_id]
        return items

    def update_response(self, resp_id: int, data: QuickResponseUpdate) -> Optional[dict]:
        resp = self._responses.get(resp_id)
        if not resp:
            return None
        update_data = data.model_dump(exclude_unset=True)
        if update_data.get("category_id") is not None:
            if update_data["category_id"] not in self._categories:
                raise ValueError("分类不存在")
        for key, value in update_data.items():
            if value is not None:
                resp[key] = value
        self._save("responses")
        return resp

    def delete_response(self, resp_id: int) -> bool:
        if resp_id in self._responses:
            del self._responses[resp_id]
            self._save("responses")
            return True
        return False


db = MemoryDB()

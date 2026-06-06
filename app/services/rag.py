"""灵枢 - 知识库服务（关键词检索 + JSON 持久化）"""
import json
import re
from pathlib import Path
from typing import Optional
from uuid import uuid4

from ..json_store import JsonStore

DATA_DIR = Path(__file__).resolve().parent.parent.parent / "data"
KB_FILE = DATA_DIR / "knowledge_base.json"


class KnowledgeBase:
    """轻量级知识库：文档管理 + 关键词检索 + JSON 文件持久化"""

    def __init__(self):
        self._store = JsonStore(KB_FILE)
        self._docs: dict[str, dict] = {}
        self._load()

    def _load(self):
        try:
            data = self._store.load()
            if data:
                self._docs = data
        except (json.JSONDecodeError, OSError):
            self._docs = {}

    def _save(self):
        self._store.save(self._docs)

    def add_document(self, doc_id: str, title: str, content: str) -> int:
        chunks = self._chunk_text(content)
        self._docs[doc_id] = {
            "title": title,
            "content": content,
            "chunks": chunks,
        }
        self._save()
        return len(chunks)

    def get_document(self, doc_id: str) -> Optional[dict]:
        doc = self._docs.get(doc_id)
        if doc is None:
            return None
        return {
            "doc_id": doc_id,
            "title": doc["title"],
            "content": doc["content"],
            "chunks": len(doc["chunks"]),
        }

    def update_document(self, doc_id: str, title: str, content: str) -> bool:
        if doc_id not in self._docs:
            return False
        chunks = self._chunk_text(content)
        self._docs[doc_id] = {
            "title": title,
            "content": content,
            "chunks": chunks,
        }
        self._save()
        return True

    def delete_document(self, doc_id: str) -> bool:
        if doc_id in self._docs:
            del self._docs[doc_id]
            self._save()
            return True
        return False

    def list_documents(self) -> list[dict]:
        return [
            {"doc_id": did, "title": doc["title"], "chunks": len(doc["chunks"])}
            for did, doc in self._docs.items()
        ]

    @staticmethod
    def new_doc_id() -> str:
        return uuid4().hex[:12]

    def search(self, query: str, top_k: int = 3) -> list[dict]:
        """关键词检索（中文单字/双字 + 英文词），标题匹配加权"""
        query_words = self._tokenize(query)
        if not query_words:
            return []

        title_words = self._tokenize(query)
        scored = []
        for doc_id, doc in self._docs.items():
            title_tokens = self._tokenize(doc["title"])
            title_bonus = sum(1 for w in title_words if w in title_tokens) * 0.5

            for i, chunk in enumerate(doc["chunks"]):
                chunk_words = self._tokenize(chunk)
                matches = sum(1 for w in query_words if w in chunk_words)
                if matches > 0 or title_bonus > 0:
                    score = matches / len(query_words) + title_bonus
                    scored.append({
                        "doc_id": doc_id,
                        "title": doc["title"],
                        "chunk_index": i,
                        "content": chunk,
                        "score": score,
                    })

        scored.sort(key=lambda x: x["score"], reverse=True)
        return scored[:top_k]

    def flush(self):
        self._store.flush()

    @staticmethod
    def _tokenize(text: str) -> set[str]:
        text = text.lower()
        words = set(re.findall(r"[a-z0-9]+", text))
        chinese_chars = re.findall(r"[\u4e00-\u9fff]+", text)
        for c in chinese_chars:
            for i in range(len(c)):
                words.add(c[i])
                if i + 1 < len(c):
                    words.add(c[i:i + 2])
        return words

    @staticmethod
    def _chunk_text(text: str, chunk_size: int = 500, overlap: int = 50) -> list[str]:
        if len(text) <= chunk_size:
            return [text]

        chunks = []
        start = 0
        while start < len(text):
            end = start + chunk_size
            if end >= len(text):
                chunks.append(text[start:])
                break
            pos = text.rfind("\n\n", start, end)
            if pos > start:
                end = pos
            else:
                pos = text.rfind("\n", start, end)
                if pos > start:
                    end = pos
            chunks.append(text[start:end])
            start = end - overlap
        return chunks


kb = KnowledgeBase()

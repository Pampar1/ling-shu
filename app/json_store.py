"""灵枢 - JSON 持久化工具（防抖写入）"""
import json
import threading
from pathlib import Path
from typing import Any, Optional


class JsonStore:
    """JSON 文件读写，支持防抖批量写入以减少 I/O"""

    def __init__(self, path: Path, debounce_sec: float = 0.3):
        self.path = path
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._debounce_sec = debounce_sec
        self._lock = threading.Lock()
        self._timer: Optional[threading.Timer] = None
        self._pending: Any = None

    def load(self) -> Any:
        if not self.path.exists():
            return None
        return json.loads(self.path.read_text(encoding="utf-8"))

    def save(self, data: Any, *, immediate: bool = False):
        with self._lock:
            self._pending = data
            if immediate:
                self._flush_locked()
                return
            if self._timer:
                self._timer.cancel()
            self._timer = threading.Timer(self._debounce_sec, self._flush)
            self._timer.daemon = True
            self._timer.start()

    def _flush(self):
        with self._lock:
            self._flush_locked()

    def _flush_locked(self):
        if self._timer:
            self._timer.cancel()
            self._timer = None
        if self._pending is not None:
            self.path.write_text(
                json.dumps(self._pending, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )

    def flush(self):
        """立即落盘（进程退出前可调用）"""
        self._flush()

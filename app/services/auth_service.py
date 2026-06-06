"""灵枢 - 认证服务：密码加密 + JWT + 用户管理 + JSON 持久化"""
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Optional

import jwt
from passlib.context import CryptContext
from pydantic import BaseModel, field_validator

from ..config import ADMIN_INITIAL_PASSWORD
from ..json_store import JsonStore

DATA_DIR = Path(__file__).resolve().parent.parent.parent / "data"
USERS_FILE = DATA_DIR / "users.json"
JWT_SECRET_FILE = DATA_DIR / ".jwt_secret"

ACCESS_TOKEN_EXPIRE_REMEMBER = timedelta(days=30)
ACCESS_TOKEN_EXPIRE_SESSION = timedelta(hours=2)
ALGORITHM = "HS256"

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


def _get_or_create_secret() -> str:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    if JWT_SECRET_FILE.exists():
        return JWT_SECRET_FILE.read_text(encoding="utf-8").strip()
    import secrets
    secret = secrets.token_hex(32)
    JWT_SECRET_FILE.write_text(secret, encoding="utf-8")
    return secret


SECRET_KEY = _get_or_create_secret()


def hash_password(password: str) -> str:
    return pwd_context.hash(password)


def verify_password(plain: str, hashed: str) -> bool:
    return pwd_context.verify(plain, hashed)


def create_token(user_id: int, role: str, remember: bool = False) -> str:
    expire = ACCESS_TOKEN_EXPIRE_REMEMBER if remember else ACCESS_TOKEN_EXPIRE_SESSION
    payload = {
        "sub": str(user_id),
        "role": role,
        "exp": datetime.now(timezone.utc) + expire,
        "iat": datetime.now(timezone.utc),
    }
    return jwt.encode(payload, SECRET_KEY, algorithm=ALGORITHM)


def decode_token(token: str) -> Optional[dict]:
    try:
        return jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
    except jwt.ExpiredSignatureError:
        return None
    except jwt.InvalidTokenError:
        return None


class UserCreate(BaseModel):
    username: str
    password: str
    role: str = "user"

    @field_validator("username")
    @classmethod
    def username_valid(cls, v):
        if len(v) < 2 or len(v) > 32:
            raise ValueError("用户名长度 2~32 个字符")
        if not v.replace("_", "").isalnum():
            raise ValueError("用户名只能包含字母、数字和下划线")
        return v

    @field_validator("password")
    @classmethod
    def password_valid(cls, v):
        if len(v) < 6:
            raise ValueError("密码至少 6 位")
        return v

    @field_validator("role")
    @classmethod
    def role_valid(cls, v):
        if v not in ("admin", "agent", "user"):
            raise ValueError("角色必须是 admin / agent / user")
        return v


class UserUpdate(BaseModel):
    username: Optional[str] = None
    password: Optional[str] = None
    role: Optional[str] = None


class UserStore:
    """用户数据管理；password_hash 仅存本地 JSON，勿提交到版本库"""

    def __init__(self):
        self._store = JsonStore(USERS_FILE)
        self._users: dict[int, dict] = {}
        self._next_id = 1
        self._username_index: dict[str, int] = {}
        self._load()

    def _save(self, *, immediate: bool = False):
        payload = {"items": {}, "next_id": self._next_id}
        for uid, u in self._users.items():
            entry = {}
            for k, v in u.items():
                if isinstance(v, datetime):
                    entry[k] = v.isoformat(sep=" ", timespec="seconds")
                else:
                    entry[k] = v
            payload["items"][str(uid)] = entry
        self._store.save(payload, immediate=immediate)

    def _load(self):
        raw = self._store.load()
        if not raw:
            return
        try:
            items = raw.get("items", {})
            self._next_id = raw.get("next_id", 1)
            for uid_str, data in items.items():
                uid = int(uid_str)
                for fld in ("created_at", "last_login"):
                    if data.get(fld):
                        try:
                            data[fld] = datetime.strptime(data[fld], "%Y-%m-%d %H:%M:%S")
                        except (ValueError, TypeError):
                            data[fld] = None
                data["id"] = uid
                self._users[uid] = data
                self._username_index[data["username"]] = uid
                if uid >= self._next_id:
                    self._next_id = uid + 1
        except (json.JSONDecodeError, KeyError, ValueError):
            pass

    def create(self, data: UserCreate) -> dict:
        if data.username in self._username_index:
            raise ValueError("用户名已存在")
        now = datetime.now()
        user = {
            "id": self._next_id,
            "username": data.username,
            "password_hash": hash_password(data.password),
            "role": data.role,
            "created_at": now,
            "last_login": None,
        }
        self._users[self._next_id] = user
        self._username_index[data.username] = self._next_id
        self._next_id += 1
        self._save()
        return self._sanitize(user)

    def authenticate(self, username: str, password: str) -> Optional[dict]:
        uid = self._username_index.get(username)
        if not uid:
            return None
        user = self._users.get(uid)
        if not user or not verify_password(password, user["password_hash"]):
            return None
        user["last_login"] = datetime.now()
        self._save()
        return self._sanitize(user)

    def get_by_id(self, user_id: int) -> Optional[dict]:
        user = self._users.get(user_id)
        return self._sanitize(user) if user else None

    def get_by_username(self, username: str) -> Optional[dict]:
        uid = self._username_index.get(username)
        return self.get_by_id(uid) if uid else None

    def list_all(self) -> list[dict]:
        return [self._sanitize(u) for u in self._users.values()]

    def update(self, user_id: int, data: UserUpdate) -> Optional[dict]:
        user = self._users.get(user_id)
        if not user:
            return None
        if data.username is not None and data.username != user["username"]:
            if data.username in self._username_index:
                raise ValueError("用户名已存在")
            del self._username_index[user["username"]]
            user["username"] = data.username
            self._username_index[data.username] = user_id
        if data.password is not None:
            user["password_hash"] = hash_password(data.password)
        if data.role is not None:
            user["role"] = data.role
        self._save()
        return self._sanitize(user)

    def delete(self, user_id: int) -> bool:
        user = self._users.pop(user_id, None)
        if user:
            self._username_index.pop(user["username"], None)
            self._save()
            return True
        return False

    def flush(self):
        self._store.flush()

    @staticmethod
    def _sanitize(user: dict) -> dict:
        return {k: v for k, v in user.items() if k != "password_hash"}


user_store = UserStore()


def ensure_admin():
    if not user_store.list_all():
        try:
            user_store.create(UserCreate(
                username="admin",
                password=ADMIN_INITIAL_PASSWORD,
                role="admin",
            ))
            print(f"[Auth] 已创建默认管理员: admin / {ADMIN_INITIAL_PASSWORD}")
            print("[Auth] 生产环境请通过 ADMIN_INITIAL_PASSWORD 环境变量修改初始密码")
        except ValueError:
            pass


ensure_admin()

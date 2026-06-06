"""灵枢 - 认证路由：注册 / 登录 / 用户管理"""
from typing import Optional
from fastapi import APIRouter, HTTPException, Header, Depends
from pydantic import BaseModel, Field

from ..config import ALLOW_PUBLIC_REGISTER
from ..services.auth_service import (
    UserCreate, UserUpdate, user_store, create_token, decode_token,
)

router = APIRouter(prefix="/auth", tags=["认证"])


# ── 请求/响应模型 ──

class LoginRequest(BaseModel):
    username: str
    password: str
    remember: bool = False


class RegisterRequest(BaseModel):
    username: str = Field(..., min_length=2, max_length=32)
    password: str = Field(..., min_length=6, max_length=64)


class UserManageCreate(BaseModel):
    username: str = Field(..., min_length=2, max_length=32)
    password: str = Field(..., min_length=6, max_length=64)
    role: str = "user"


class UserManageUpdate(BaseModel):
    username: Optional[str] = None
    password: Optional[str] = None
    role: Optional[str] = None


# ── 依赖 ──

async def get_current_user(authorization: str = Header(None)):
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(401, "未登录")
    payload = decode_token(authorization[7:])
    if not payload:
        raise HTTPException(401, "登录已过期，请重新登录")
    user = user_store.get_by_id(int(payload["sub"]))
    if not user:
        raise HTTPException(401, "用户不存在")
    return user


async def require_admin(user: dict = Depends(get_current_user)):
    if user["role"] != "admin":
        raise HTTPException(403, "权限不足，需要管理员权限")
    return user


ROLES_HIERARCHY = {"admin": 3, "agent": 2, "user": 1}

def require_role(min_role: str):
    """生成依赖检查函数"""
    async def checker(user: dict = Depends(get_current_user)):
        if ROLES_HIERARCHY.get(user["role"], 0) < ROLES_HIERARCHY.get(min_role, 1):
            raise HTTPException(403, "权限不足")
        return user
    return checker


# ── API ──

@router.post("/register")
def register(data: RegisterRequest):
    """注册新账号"""
    if not ALLOW_PUBLIC_REGISTER:
        raise HTTPException(status_code=403, detail="当前不允许公开注册")
    try:
        user = user_store.create(UserCreate(
            username=data.username,
            password=data.password,
            role="user",
        ))
        token = create_token(user["id"], user["role"], remember=False)
        return {"token": token, "user": user}
    except ValueError as e:
        raise HTTPException(400, str(e))


@router.post("/login")
def login(data: LoginRequest):
    """登录"""
    user = user_store.authenticate(data.username, data.password)
    if not user:
        raise HTTPException(401, "用户名或密码错误")
    token = create_token(user["id"], user["role"], remember=data.remember)
    return {"token": token, "user": user}


@router.get("/me")
def me(user: dict = Depends(get_current_user)):
    """获取当前登录用户信息"""
    return user_store.get_by_id(user["id"])


@router.post("/refresh")
def refresh(user: dict = Depends(get_current_user)):
    """刷新 token（延长有效期）"""
    new_token = create_token(user["id"], user["role"], remember=True)
    return {"token": new_token}


# ── 用户管理（仅 admin）───

@router.get("/users")
def list_users(_=Depends(require_admin)):
    """获取所有用户列表（仅管理员）"""
    return user_store.list_all()


@router.post("/users")
def create_user(data: UserManageCreate, _=Depends(require_admin)):
    """管理员创建用户"""
    try:
        user = user_store.create(UserCreate(
            username=data.username,
            password=data.password,
            role=data.role,
        ))
        return user
    except ValueError as e:
        raise HTTPException(400, str(e))


@router.put("/users/{user_id}")
def update_user(user_id: int, data: UserManageUpdate, _=Depends(require_admin)):
    """管理员修改用户"""
    try:
        update = UserUpdate(
            username=data.username,
            password=data.password,
            role=data.role,
        )
        user = user_store.update(user_id, update)
        if not user:
            raise HTTPException(404, "用户不存在")
        return user
    except ValueError as e:
        raise HTTPException(400, str(e))


@router.delete("/users/{user_id}")
def delete_user(user_id: int, _=Depends(require_admin)):
    """管理员删除用户"""
    if not user_store.delete(user_id):
        raise HTTPException(404, "用户不存在")
    return {"ok": True}

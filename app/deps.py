"""灵枢 - 路由依赖（权限、当前用户）"""
from fastapi import Depends, HTTPException, Request

ROLES_HIERARCHY = {"admin": 3, "agent": 2, "user": 1}


def get_current_user(request: Request) -> dict:
    """从 Auth 中间件注入的 request.state 读取当前用户"""
    user = getattr(request.state, "user", None)
    if not user:
        raise HTTPException(status_code=401, detail="未登录")
    return user


def require_role(min_role: str):
    """生成最低角色要求的依赖"""
    async def checker(user: dict = Depends(get_current_user)):
        if ROLES_HIERARCHY.get(user["role"], 0) < ROLES_HIERARCHY.get(min_role, 1):
            raise HTTPException(status_code=403, detail="权限不足")
        return user
    return checker

"""灵枢 - Agent 路由（ReAct 多工具 Agent）"""
import json

from fastapi import APIRouter, HTTPException, Depends, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from ..rate_limit import rate_limit_ai
from ..routers.chat import STREAM_HEADERS
from ..services.llm import check_api_key
from ..services.agent_engine import agent_chat_full

router = APIRouter(prefix="/agent", tags=["AI Agent"])


class AgentRequest(BaseModel):
    message: str = Field(..., min_length=1)
    history: list[dict] = []


@router.post("/chat")
async def agent_chat_endpoint(
    data: AgentRequest,
    request: Request,
    _: None = Depends(rate_limit_ai),
):
    if not check_api_key():
        raise HTTPException(status_code=400, detail="请先配置 DEEPSEEK_API_KEY（在 .env 文件中设置）")

    user = getattr(request.state, "user", None)
    user_id = user["id"] if user else None

    async def generate():
        async for chunk in agent_chat_full(data.message, data.history, user_id=user_id):
            yield f"data: {json.dumps(chunk, ensure_ascii=False)}\n\n"
        yield "data: [DONE]\n\n"

    return StreamingResponse(
        generate(),
        media_type="text/event-stream; charset=utf-8",
        headers=STREAM_HEADERS,
    )

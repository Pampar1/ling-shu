"""灵枢 - AI 智能问答路由（RAG + 流式输出）"""
from fastapi import APIRouter, HTTPException, Depends
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from ..rate_limit import rate_limit_ai
from ..services.llm import chat_stream, check_api_key
from ..services.rag import kb

router = APIRouter(prefix="/chat", tags=["AI 智能问答"])

STREAM_HEADERS = {
    "Cache-Control": "no-cache",
    "Connection": "keep-alive",
    "X-Accel-Buffering": "no",
}


class ChatMessage(BaseModel):
    role: str = Field(..., pattern="^(user|assistant|system)$")
    content: str


class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1)
    history: list[ChatMessage] = []


SYSTEM_PROMPT = """你是一个智能客服助手「灵枢」。你的职责是回答用户的问题。
回答请遵循：
1. 简洁、友好
2. 如果你不确定，请告诉用户"我不确定，已为您转人工"
3. 对于技术问题，给出具体的操作步骤
4. 请在回答末尾附上参考来源（如果有）"""


@router.post("")
async def chat(data: ChatRequest, _: None = Depends(rate_limit_ai)):
    if not check_api_key():
        raise HTTPException(status_code=400, detail="请先配置 DEEPSEEK_API_KEY（在 .env 文件中设置）")

    docs = kb.search(data.message, top_k=3)

    context = ""
    if docs:
        context = "以下是知识库中的相关文档，请参考它们来回答用户问题：\n\n"
        context += "\n---\n".join(f"[{d['title']}]\n{d['content']}" for d in docs)
        context += "\n\n请基于以上内容回答问题。如果问题与以上内容无关，请忽略以上内容。"

    messages = [{"role": "system", "content": SYSTEM_PROMPT + "\n\n" + context}]
    for h in data.history:
        messages.append({"role": h.role, "content": h.content})
    messages.append({"role": "user", "content": data.message})

    async def generate():
        async for chunk in chat_stream(messages):
            yield chunk
        if docs:
            yield "\n\n---\n📚 **参考来源**：\n" + "\n".join(f"- {d['title']}" for d in docs)

    return StreamingResponse(
        generate(),
        media_type="text/plain; charset=utf-8",
        headers=STREAM_HEADERS,
    )

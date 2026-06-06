"""灵枢 - ReAct Agent 引擎"""
import asyncio
import json
from datetime import datetime
from typing import Optional

from ..database import db
from ..models import TicketCreate, TicketUpdate, TicketPriority
from .rag import kb
from .llm import chat_complete, chat_stream, check_api_key


TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "search_knowledge",
            "description": "搜索知识库，查找与用户问题相关的文档内容",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "搜索关键词"},
                },
                "required": ["query"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "create_ticket",
            "description": "创建工单，当用户的问题需要人工处理时使用",
            "parameters": {
                "type": "object",
                "properties": {
                    "title": {"type": "string", "description": "工单标题"},
                    "content": {"type": "string", "description": "问题描述"},
                    "priority": {"type": "string", "enum": ["low", "medium", "high", "urgent"]},
                },
                "required": ["title", "content"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_ticket_status",
            "description": "查询指定工单的当前状态",
            "parameters": {
                "type": "object",
                "properties": {
                    "ticket_id": {"type": "integer", "description": "工单编号（数字）"},
                },
                "required": ["ticket_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "update_ticket_status",
            "description": "更新工单的处理状态",
            "parameters": {
                "type": "object",
                "properties": {
                    "ticket_id": {"type": "integer", "description": "工单编号"},
                    "status": {"type": "string", "enum": ["open", "processing", "resolved", "closed"]},
                },
                "required": ["ticket_id", "status"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_current_time",
            "description": "获取当前的日期和时间",
            "parameters": {"type": "object", "properties": {}},
        },
    },
]

SYSTEM_PROMPT = """你是「灵枢」智能客服助手，正在为用户提供在线帮助。你是一个亲切、专业、有温度的客服人员。

你可以查询工单进度、创建工单、搜索常见问题等，以解决用户遇到的问题。

请遵循以下原则：
- 语气亲切自然，像真人客服一样和用户交流
- 不要告诉用户你在调用什么工具，直接给出结果
- 回答简洁有用，不啰嗦
- 用户问题需要进一步处理时，创建工单并告知编号"""

VALID_PRIORITIES = {p.value for p in TicketPriority}


async def execute_tool(name: str, args: dict, user_id: Optional[int] = None) -> str:
    if name == "search_knowledge":
        results = kb.search(args.get("query", ""))
        if not results:
            return "知识库中未找到相关文档。"
        return "\n\n".join(f"[{r['title']}] {r['content'][:300]}" for r in results)

    elif name == "create_ticket":
        priority = args.get("priority", "medium")
        if priority not in VALID_PRIORITIES:
            priority = "medium"
        try:
            data = TicketCreate(
                title=args.get("title", "无标题"),
                content=args.get("content", ""),
                priority=priority,
            )
        except Exception as e:
            return f"创建工单失败：{e}"
        ticket = db.create_ticket(data, user_id=user_id)
        return f"工单已创建，编号 #{ticket['id']}，优先级：{ticket['priority']}，当前状态：{ticket['status']}"

    elif name == "get_ticket_status":
        tid = args.get("ticket_id")
        if tid is None:
            return "错误：未提供工单编号"
        ticket = db.get_ticket(int(tid))
        if not ticket:
            return f"工单 #{tid} 不存在。"
        return (f"工单 #{ticket['id']}：{ticket['title']}\n"
                f"状态：{ticket['status']} | 优先级：{ticket['priority']}\n"
                f"创建时间：{ticket['created_at'].strftime('%Y-%m-%d %H:%M')}")

    elif name == "update_ticket_status":
        tid = args.get("ticket_id")
        status = args.get("status")
        if tid is None or not status:
            return "错误：缺少必要参数"
        data = TicketUpdate(status=status)
        ticket = db.update_ticket(int(tid), data)
        if not ticket:
            return f"工单 #{tid} 不存在。"
        return f"工单 #{ticket['id']} 状态已更新为：{ticket['status']}"

    elif name == "get_current_time":
        now = datetime.now()
        return f"当前时间：{now.strftime('%Y年%m月%d日 %H:%M:%S')}（北京时间）"

    return f"未知工具：{name}"


async def agent_chat_full(user_message: str, history: list[dict], user_id: Optional[int] = None):
    if not check_api_key():
        yield {"type": "error", "content": "请先在 .env 中配置 DEEPSEEK_API_KEY"}
        return

    messages = history.copy() if history else []
    if not messages or messages[0].get("role") != "system":
        messages.insert(0, {"role": "system", "content": SYSTEM_PROMPT})

    messages.append({"role": "user", "content": user_message})

    max_steps = 5
    for step in range(max_steps):
        response = await chat_complete(messages, tools=TOOLS)

        if "error" in response:
            yield {"type": "error", "content": response["error"]}
            return

        content = response.get("content", "") or ""
        tool_calls = response.get("tool_calls", [])

        if not tool_calls:
            if content:
                # 真正的流式输出：调用 streaming API 逐 token 返回
                async for piece in chat_stream(messages):
                    if piece:
                        yield {"type": "text", "content": piece}
            else:
                async for piece in chat_stream(messages):
                    if piece:
                        yield {"type": "text", "content": piece}
            return

        messages.append({
            "role": "assistant",
            "content": content or None,
            "tool_calls": tool_calls,
        })

        for tc in tool_calls:
            func_name = tc["function"]["name"]
            try:
                args = json.loads(tc["function"]["arguments"])
            except (json.JSONDecodeError, KeyError):
                args = {}

            result = await execute_tool(func_name, args, user_id=user_id)

            messages.append({
                "role": "tool",
                "tool_call_id": tc.get("id", ""),
                "content": result,
            })

    yield {"type": "final", "content": "已尝试多次处理，建议转人工客服跟进。"}

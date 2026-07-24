import json
from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, WebSocket, WebSocketDisconnect
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Conversation, Execution
from app.db.session import get_session
from app.routers.auth import get_current_user
from app.db.models import User

router = APIRouter(prefix="/agents", tags=["agents"])


class ExecutionResponse:
    def __init__(self, exec_: Execution):
        self.id = str(exec_.id)
        self.user_id = str(exec_.user_id)
        self.conversation_id = str(exec_.conversation_id) if exec_.conversation_id else None
        self.agent_name = exec_.agent_name
        self.input_data = exec_.input_data
        self.output_data = exec_.output_data
        self.status = exec_.status
        self.error_message = exec_.error_message
        self.duration_ms = exec_.duration_ms
        self.model_version = exec_.model_version
        self.created_at = exec_.created_at.isoformat() if exec_.created_at else None
        self.completed_at = exec_.completed_at.isoformat() if exec_.completed_at else None


@router.get("/status")
async def get_agent_status(user: User = Depends(get_current_user)):
    return {
        "status": "running",
        "agents": [
            {
                "name": "intent_classifier",
                "status": "active",
                "version": "1.0",
            },
            {
                "name": "sheet_agent",
                "status": "active",
                "version": "2.1",
            },
            {
                "name": "analytics_agent",
                "status": "active",
                "version": "1.3",
            },
            {
                "name": "knowledge_agent",
                "status": "maintenance",
                "version": "1.0",
            },
        ],
    }


@router.get("/executions")
async def list_executions(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    status: Optional[str] = None,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    query = select(Execution).order_by(Execution.created_at.desc())
    if user.role != "admin":
        query = query.where(Execution.user_id == user.id)
    if status:
        query = query.where(Execution.status == status)
    offset = (page - 1) * page_size
    result = await session.execute(query.offset(offset).limit(page_size))
    executions = result.scalars().all()
    count_query = select(Execution)
    if user.role != "admin":
        count_query = count_query.where(Execution.user_id == user.id)
    if status:
        count_query = count_query.where(Execution.status == status)
    count_result = await session.execute(count_query)
    total = len(count_result.scalars().all())
    return {
        "items": [ExecutionResponse(e).__dict__ for e in executions],
        "total": total,
        "page": page,
        "page_size": page_size,
    }


@router.get("/executions/{execution_id}")
async def get_execution(
    execution_id: str,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    result = await session.execute(select(Execution).where(Execution.id == execution_id))
    exec_ = result.scalar_one_or_none()
    if not exec_:
        raise HTTPException(status_code=404, detail="Execution not found")
    if user.role != "admin" and exec_.user_id != user.id:
        raise HTTPException(status_code=403, detail="Access denied")
    return ExecutionResponse(exec_).__dict__


@router.get("/conversations")
async def list_conversations(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    query = select(Conversation).order_by(Conversation.created_at.desc())
    if user.role != "admin":
        query = query.where(Conversation.user_id == user.id)
    offset = (page - 1) * page_size
    result = await session.execute(query.offset(offset).limit(page_size))
    conversations = result.scalars().all()
    return {
        "items": [
            {
                "id": str(c.id),
                "user_id": str(c.user_id),
                "platform": c.platform,
                "platform_thread_id": c.platform_thread_id,
                "intent": c.intent,
                "status": c.status,
                "created_at": c.created_at.isoformat() if c.created_at else None,
            }
            for c in conversations
        ],
        "page": page,
        "page_size": page_size,
    }


class ConnectionManager:
    def __init__(self):
        self.active_connections: dict[str, list[WebSocket]] = {}

    async def connect(self, websocket: WebSocket, agent_name: str):
        await websocket.accept()
        if agent_name not in self.active_connections:
            self.active_connections[agent_name] = []
        self.active_connections[agent_name].append(websocket)

    def disconnect(self, websocket: WebSocket, agent_name: str):
        if agent_name in self.active_connections:
            self.active_connections[agent_name].remove(websocket)
            if not self.active_connections[agent_name]:
                del self.active_connections[agent_name]

    async def broadcast(self, agent_name: str, message: dict):
        if agent_name in self.active_connections:
            for ws in self.active_connections[agent_name]:
                try:
                    await ws.send_json(message)
                except Exception:
                    pass


manager = ConnectionManager()


@router.websocket("/ws/{agent_name}")
async def agent_websocket(websocket: WebSocket, agent_name: str):
    await manager.connect(websocket, agent_name)
    try:
        while True:
            data = await websocket.receive_text()
            message = json.loads(data)
            await manager.broadcast(agent_name, message)
    except WebSocketDisconnect:
        manager.disconnect(websocket, agent_name)
    except Exception:
        manager.disconnect(websocket, agent_name)

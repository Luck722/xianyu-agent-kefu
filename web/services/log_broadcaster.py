"""WebSocket 日志广播器（支持跨线程）"""
import asyncio
from collections import deque
from typing import Set, Deque, Tuple
from fastapi import WebSocket


class LogBroadcaster:
    """管理 WebSocket 连接并广播日志"""

    def __init__(self):
        self.connections: Set[WebSocket] = set()
        self._queue: Deque[Tuple[str, str, dict]] = deque(maxlen=500)
        self._main_loop: asyncio.AbstractEventLoop = None

    def set_main_loop(self, loop: asyncio.AbstractEventLoop):
        self._main_loop = loop

    async def connect(self, websocket: WebSocket):
        await websocket.accept()
        self.connections.add(websocket)

    def disconnect(self, websocket: WebSocket):
        self.connections.discard(websocket)

    def enqueue(self, message: str, level: str = "INFO", extra: dict = None):
        """线程安全：从任意线程入队日志"""
        self._queue.append((message, level, extra or {}))

    async def drain_queue(self):
        """在主事件循环中消费队列并广播"""
        while self._queue:
            message, level, extra = self._queue.popleft()
            if extra.get("type") == "conversation":
                await self._send_all({"type": "conversation", **extra})
            else:
                await self._send_all({"type": "log", "level": level, "message": message})

    async def _send_all(self, payload: dict):
        if not self.connections:
            return
        dead = set()
        for ws in self.connections:
            try:
                await ws.send_json(payload)
            except Exception:
                dead.add(ws)
        for ws in dead:
            self.connections.discard(ws)

    async def broadcast(self, message: str, level: str = "INFO"):
        await self._send_all({"type": "log", "level": level, "message": message})

    async def broadcast_conversation(self, data: dict):
        await self._send_all({"type": "conversation", **data})


log_broadcaster = LogBroadcaster()

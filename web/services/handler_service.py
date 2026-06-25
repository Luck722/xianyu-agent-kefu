"""RPA 消息处理器服务 - Web 与 CLI/GUI 共用"""
import asyncio
import threading
from typing import Optional
from loguru import logger

from config import Config
from logger_setup import setup_logger
from message_handler import MessageHandler


class HandlerService:
    """MessageHandler 单例生命周期管理"""

    _instance: Optional["HandlerService"] = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._initialized = False
        return cls._instance

    def __init__(self):
        if self._initialized:
            return
        self._initialized = True
        self.handler: Optional[MessageHandler] = None
        self.loop: Optional[asyncio.AbstractEventLoop] = None
        self.thread: Optional[threading.Thread] = None
        self.status = "stopped"  # stopped | starting | running | paused | error
        self.last_error: Optional[str] = None

    def get_status(self) -> dict:
        running = self.handler is not None and self.handler.running
        paused = self.handler.is_paused if self.handler else False
        if running and paused:
            state = "paused"
        elif running:
            state = "running"
        else:
            state = self.status if self.status != "starting" else "stopped"
        return {
            "status": state,
            "running": running,
            "paused": paused,
            "last_error": self.last_error,
        }

    def start(self) -> dict:
        if self.handler and self.handler.running:
            return {"ok": False, "message": "已在运行中"}

        if not Config.validate():
            self.status = "error"
            self.last_error = "配置验证失败，请检查 Coze Token 和 Bot ID"
            return {"ok": False, "message": self.last_error}

        self.status = "starting"
        self.last_error = None
        self.thread = threading.Thread(target=self._run, daemon=True)
        self.thread.start()
        return {"ok": True, "message": "正在启动..."}

    def stop(self) -> dict:
        if self.handler:
            self.handler.running = False
            self.handler.is_paused = False
        if self.loop and self.loop.is_running():
            asyncio.run_coroutine_threadsafe(self._async_stop(), self.loop)
        self.status = "stopped"
        return {"ok": True, "message": "正在停止..."}

    def pause(self) -> dict:
        if not self.handler or not self.handler.running:
            return {"ok": False, "message": "服务未运行"}
        self.handler.is_paused = True
        self.status = "paused"
        return {"ok": True, "message": "已暂停"}

    def resume(self) -> dict:
        if not self.handler or not self.handler.running:
            return {"ok": False, "message": "服务未运行"}
        self.handler.is_paused = False
        self.status = "running"
        return {"ok": True, "message": "已恢复"}

    def _run(self):
        try:
            setup_logger()
            self.loop = asyncio.new_event_loop()
            asyncio.set_event_loop(self.loop)
            self.handler = MessageHandler()
            self.status = "running"
            self.loop.run_until_complete(self.handler.start())
        except Exception as e:
            logger.error(f"Handler 运行出错: {e}")
            self.status = "error"
            self.last_error = str(e)
        finally:
            self.status = "stopped"
            self.handler = None

    async def _async_stop(self):
        if self.handler:
            await self.handler.stop()


handler_service = HandlerService()

"""FastAPI Web 控制台"""
import asyncio
import sys
from pathlib import Path

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))

from fastapi import FastAPI, WebSocket, WebSocketDisconnect, Body
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from fastapi.middleware.cors import CORSMiddleware
from dotenv import load_dotenv

load_dotenv(ROOT / ".env")

from contextlib import asynccontextmanager

from web.services.handler_service import handler_service
from web.services.log_broadcaster import log_broadcaster
from db_manager import db_manager


@asynccontextmanager
async def lifespan(app_instance):
    if db_manager.connect():
        db_manager.init_tables()
    log_broadcaster.set_main_loop(asyncio.get_running_loop())
    _setup_web_log_sink()
    drain_task = asyncio.create_task(_log_drain_loop())
    yield
    drain_task.cancel()


app = FastAPI(title="闲鱼智能客服 Web 控制台", version="1.0.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

STATIC_DIR = Path(__file__).parent / "static"
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


async def _log_drain_loop():
    """定期把 RPA 线程产生的日志转发到 WebSocket"""
    while True:
        await log_broadcaster.drain_queue()
        await asyncio.sleep(0.3)


def _setup_web_log_sink():
    """将 loguru 日志转发到 WebSocket（跨线程安全）"""
    from loguru import logger

    def web_sink(message):
        record = message.record
        level = record["level"].name
        text = record["message"]
        log_broadcaster.enqueue(text, level)

    logger.add(web_sink, level="INFO", format="{message}")


@app.get("/")
async def index():
    return FileResponse(STATIC_DIR / "index.html")


# ---------- 看板 API ----------

@app.get("/api/dashboard/summary")
async def dashboard_summary():
    return db_manager.get_dashboard_summary()


@app.get("/api/dashboard/trend")
async def dashboard_trend(days: int = 7):
    return db_manager.get_dashboard_trend(days=min(days, 30))


@app.get("/api/dashboard/order-distribution")
async def order_distribution():
    return db_manager.get_order_distribution()


@app.get("/api/conversations/recent")
async def recent_conversations(limit: int = 50):
    return db_manager.get_recent_metrics(limit=min(limit, 100))


@app.post("/api/dashboard/seed-demo")
async def seed_demo_data():
    """加载女装店铺全套演示数据（商品/买家/对话/看板）"""
    from seed_women_shop import run_seed_women_shop

    try:
        stats = run_seed_women_shop()
        message = (
            f"已加载女装店铺演示数据：{stats['products']} 个商品、"
            f"{stats['users']} 位买家、{stats['conversation_history']} 条对话、"
            f"{stats['service_metrics']} 条看板记录"
        )
        return {"ok": True, "message": message, "stats": stats}
    except Exception as e:
        return {"ok": False, "message": f"加载失败: {e}"}


# ---------- 控制 API ----------

@app.get("/api/control/status")
async def control_status():
    return handler_service.get_status()


@app.post("/api/control/start")
async def control_start():
    return handler_service.start()


@app.post("/api/control/stop")
async def control_stop():
    return handler_service.stop()


@app.post("/api/control/pause")
async def control_pause():
    return handler_service.pause()


@app.post("/api/control/resume")
async def control_resume():
    return handler_service.resume()


# ---------- 配置 API ----------

@app.get("/api/config")
async def get_config():
    import os
    from config import Config
    return {
        "coze_api_token_set": bool(os.getenv("COZE_API_TOKEN")),
        "coze_bot_id": os.getenv("COZE_BOT_ID", ""),
        "check_interval": Config.XIANYU_CHECK_INTERVAL,
        "merge_enabled": Config.MESSAGE_MERGE_ENABLED,
        "memory_enabled": Config.MEMORY_ENABLED,
        "inactive_enabled": Config.INACTIVE_ENABLED,
        "db_host": Config.db_host,
        "db_name": Config.db_name,
    }


# ---------- 商品 API ----------

def _serialize_product(p: dict) -> dict:
    if not p:
        return {}
    row = {}
    for k, v in p.items():
        if hasattr(v, 'isoformat'):
            row[k] = v.strftime('%Y-%m-%d %H:%M:%S')
        elif v is None:
            row[k] = ''
        else:
            row[k] = str(v)
    return row


@app.get("/api/products")
async def list_products():
    products = db_manager.get_all_products()
    return [_serialize_product(p) for p in products]


@app.get("/api/products/{item_id}")
async def get_product(item_id: str):
    product = db_manager.get_product(item_id)
    if not product:
        return {"ok": False, "message": "商品不存在"}
    return {"ok": True, "product": _serialize_product(product)}


@app.post("/api/products")
async def create_product(body: dict = Body(...)):
    item_id = str(body.get("item_id", "")).strip()
    title = str(body.get("title", "")).strip()
    price = str(body.get("price", "")).strip() or None
    notes = str(body.get("notes", "")).strip() or None
    if not item_id:
        return {"ok": False, "message": "商品 ID 不能为空"}
    if not title:
        return {"ok": False, "message": "标题不能为空"}
    if db_manager.get_product(item_id):
        return {"ok": False, "message": f"商品 ID {item_id} 已存在"}
    if db_manager.add_or_update_product(item_id, title, price, notes):
        return {"ok": True, "message": "添加成功", "product": _serialize_product(db_manager.get_product(item_id))}
    return {"ok": False, "message": "添加失败"}


@app.put("/api/products/{item_id}")
async def update_product(item_id: str, body: dict = Body(...)):
    if not db_manager.get_product(item_id):
        return {"ok": False, "message": "商品不存在"}
    title = str(body.get("title", "")).strip()
    price = str(body.get("price", "")).strip() or None
    notes = str(body.get("notes", "")).strip() or None
    if not title:
        return {"ok": False, "message": "标题不能为空"}
    if db_manager.add_or_update_product(item_id, title, price, notes):
        return {"ok": True, "message": "更新成功", "product": _serialize_product(db_manager.get_product(item_id))}
    return {"ok": False, "message": "更新失败"}


@app.delete("/api/products/{item_id}")
async def delete_product(item_id: str):
    if not db_manager.get_product(item_id):
        return {"ok": False, "message": "商品不存在"}
    if db_manager.delete_product(item_id):
        return {"ok": True, "message": "删除成功"}
    return {"ok": False, "message": "删除失败"}


# ---------- WebSocket 日志 ----------

@app.websocket("/ws/logs")
async def websocket_logs(websocket: WebSocket):
    await log_broadcaster.connect(websocket)
    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        log_broadcaster.disconnect(websocket)


def run(host: str = "0.0.0.0", port: int = 8080):
    import uvicorn
    uvicorn.run("web.app:app", host=host, port=port, reload=False)


if __name__ == "__main__":
    run()

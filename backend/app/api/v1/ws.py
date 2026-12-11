import asyncio
import json
from datetime import datetime, timezone

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from app.websocket.manager import ws_manager

router = APIRouter(tags=["WebSocket"])


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


@router.websocket("/ws/prices")
async def websocket_prices_endpoint(websocket: WebSocket):
    await ws_manager.connect(websocket)
    try:
        while True:
            try:
                raw_msg = await asyncio.wait_for(websocket.receive_text(), timeout=25.0)
                if raw_msg.strip().lower() == "ping":
                    await websocket.send_json({"event": "pong", "timestamp": _utc_now_iso()})
                else:
                    try:
                        parsed = json.loads(raw_msg)
                        if isinstance(parsed, dict) and parsed.get("type") == "ping":
                            await websocket.send_json({"event": "pong", "timestamp": _utc_now_iso()})
                    except json.JSONDecodeError:
                        pass
            except asyncio.TimeoutError:
                # Gửi heartbeat định kỳ để Nginx không đóng kết nối nhàn rỗi
                await websocket.send_json({"event": "ping", "timestamp": _utc_now_iso()})
    except WebSocketDisconnect:
        pass
    except Exception:
        pass
    finally:
        ws_manager.disconnect(websocket)
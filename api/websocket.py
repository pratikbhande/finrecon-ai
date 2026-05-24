import asyncio
import json
import logging
from fastapi import WebSocket, WebSocketDisconnect

from anthropic import AsyncAnthropic

from pipeline.processor import ExceptionProcessor
from pipeline.hitl_handler import HITLHandler
from config.settings import settings

logger = logging.getLogger(__name__)

hitl_handler = HITLHandler()


class ConnectionManager:
    def __init__(self) -> None:
        self.active: dict[str, WebSocket] = {}

    async def connect(self, ws: WebSocket, client_id: str) -> None:
        await ws.accept()
        self.active[client_id] = ws

    def disconnect(self, client_id: str) -> None:
        self.active.pop(client_id, None)

    async def send(self, client_id: str, data: dict) -> None:
        ws = self.active.get(client_id)
        if ws:
            try:
                await ws.send_json(data)
            except Exception:
                self.disconnect(client_id)


manager = ConnectionManager()


async def handle_pipeline_ws(ws: WebSocket, client_id: str) -> None:
    await manager.connect(ws, client_id)

    async def send_fn(data: dict) -> None:
        await manager.send(client_id, data)

    pipeline_task: asyncio.Task | None = None

    try:
        while True:
            raw = await ws.receive_text()
            msg = json.loads(raw)

            if msg.get("type") == "process_exception":
                exception = msg["exception"]
                prompt_version = msg.get("prompt_version", settings.prompt_version)

                async def run_pipeline(exc: dict, pv: str) -> None:
                    client = AsyncAnthropic(
                        api_key=settings.anthropic_api_key,
                        base_url="https://api.anthropic.com",
                    )
                    processor = ExceptionProcessor(
                        client,
                        prompt_version=pv,
                        hitl_handler=hitl_handler,
                        send_fn=send_fn,
                    )
                    try:
                        await processor.process(exc)
                    except Exception as e:
                        logger.error("Pipeline error: %s", e)
                        await send_fn({"type": "pipeline_error", "error": str(e)})

                if pipeline_task and not pipeline_task.done():
                    pipeline_task.cancel()

                pipeline_task = asyncio.create_task(
                    run_pipeline(exception, prompt_version)
                )

            elif msg.get("type") == "hitl_decision":
                trace_id = msg.get("trace_id")
                decision = {
                    "decision": msg.get("decision", "escalated"),
                    "action": msg.get("action", "escalate"),
                    "notes": msg.get("notes", ""),
                    "reviewer_name": msg.get("reviewer_name", "reviewer"),
                }
                hitl_handler.submit_decision(trace_id, decision)

    except WebSocketDisconnect:
        if pipeline_task and not pipeline_task.done():
            pipeline_task.cancel()
        manager.disconnect(client_id)
    except Exception as e:
        logger.error("WebSocket error: %s", e)
        if pipeline_task and not pipeline_task.done():
            pipeline_task.cancel()
        manager.disconnect(client_id)

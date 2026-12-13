"""WebSocket chat: streamed agent steps, immediate reply JSON, streamed TTS audio."""

from __future__ import annotations

import asyncio
import json
from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from sqlalchemy.orm import Session

from app.agent.agent_steps import label_for_node
from app.agent.graph import stream_graph_nodes
from app.db import SessionLocal
from app.models import AgentTraceModel
from app.routers.chat import ChatRequest, _failure_category, _response_from_graph
from app.routers.voice import iter_tts_audio

router = APIRouter()


class _GraphStreamRunner:
    def __init__(self, graph: Any, state: dict[str, Any]) -> None:
        self._it = stream_graph_nodes(graph, state)

    def next_item(self) -> tuple[str, Any] | None:
        try:
            return next(self._it)
        except StopIteration:
            return None


def _tts_lang_tag(reply_language: str | None) -> str:
    if reply_language and reply_language.lower().startswith("en"):
        return "en-IN"
    return "ur-PK"


@router.websocket("/ws/chat")
async def chat_websocket(websocket: WebSocket) -> None:
    await websocket.accept()
    graph = getattr(websocket.app.state, "agent_graph", None)

    try:
        while True:
            raw = await websocket.receive_text()
            try:
                envelope = json.loads(raw)
            except json.JSONDecodeError:
                await websocket.send_json({"type": "error", "message": "Invalid JSON"})
                continue

            if envelope.get("type") != "chat":
                await websocket.send_json({"type": "error", "message": "Expected type=chat"})
                continue

            try:
                payload = ChatRequest.model_validate(envelope)
            except Exception as exc:
                await websocket.send_json({"type": "error", "message": str(exc)})
                continue

            if graph is None:
                await websocket.send_json({"type": "error", "message": "Agent graph is not initialized"})
                continue

            await websocket.send_json(
                {
                    "type": "step",
                    "id": "connected",
                    "label": "Connected",
                    "status": "done",
                }
            )

            state_input = {
                "session_id": payload.session_id,
                "reply_text": payload.message,
                "channel": payload.channel,
                "interrupted": payload.interrupted,
                "reply_language": payload.reply_language,
                "input_language": payload.input_language,
            }

            runner = _GraphStreamRunner(graph, state_input)
            seen_nodes: list[str] = []
            final_values: dict[str, Any] | None = None

            while True:
                item = await asyncio.to_thread(runner.next_item)
                if item is None:
                    break
                kind, data = item
                if kind == "node":
                    node = str(data)
                    if seen_nodes:
                        await websocket.send_json(
                            {
                                "type": "step",
                                "id": seen_nodes[-1],
                                "label": label_for_node(seen_nodes[-1]),
                                "status": "done",
                            }
                        )
                    seen_nodes.append(node)
                    await websocket.send_json(
                        {
                            "type": "step",
                            "id": node,
                            "label": label_for_node(node),
                            "status": "active",
                        }
                    )
                elif kind == "final":
                    final_values = data if isinstance(data, dict) else {}

            if seen_nodes:
                await websocket.send_json(
                    {
                        "type": "step",
                        "id": seen_nodes[-1],
                        "label": label_for_node(seen_nodes[-1]),
                        "status": "done",
                    }
                )

            if not final_values:
                await websocket.send_json({"type": "error", "message": "Agent produced no result"})
                continue

            response = _response_from_graph(final_values, payload.session_id)
            await websocket.send_json({"type": "reply", **response})

            db: Session = SessionLocal()
            try:
                failure_category = _failure_category(response, payload.message)
                db.add(
                    AgentTraceModel(
                        session_id=payload.session_id,
                        timestamp=datetime.now(timezone.utc).isoformat(),
                        user_message=payload.message,
                        agent_reply=response["reply_text"],
                        evaluation={
                            **response["evaluation"],
                            **({"failure_category": failure_category} if failure_category else {}),
                        },
                        passed=response["evaluation"].get("passed", True) and failure_category is None,
                    )
                )
                db.commit()
            finally:
                db.close()

            reply_text = (response.get("reply_text") or "").strip()
            if payload.channel == "voice" and reply_text:
                lang = _tts_lang_tag(payload.reply_language)
                await websocket.send_json(
                    {
                        "type": "step",
                        "id": "voice",
                        "label": "Preparing voice reply",
                        "status": "active",
                    }
                )
                await websocket.send_json({"type": "tts_begin", "lang": lang})
                try:
                    async for audio_chunk in iter_tts_audio(reply_text, lang):
                        await websocket.send_bytes(audio_chunk)
                except Exception as exc:
                    await websocket.send_json(
                        {"type": "tts_error", "message": f"Voice synthesis failed: {exc}"}
                    )
                await websocket.send_json({"type": "tts_end"})
                await websocket.send_json(
                    {
                        "type": "step",
                        "id": "voice",
                        "label": "Voice ready",
                        "status": "done",
                    }
                )

            await websocket.send_json({"type": "done"})
    except WebSocketDisconnect:
        return
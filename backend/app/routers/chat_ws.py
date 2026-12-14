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
from app.agent.ordering_agent import ordering_agent_enabled, run_ordering_turn
from app.db import SessionLocal
from app.models import AgentTraceModel
from app.routers.chat import ChatRequest, _failure_category, _response_from_graph
from app.routers.voice import iter_tts_audio
from app.voice.stream_plan import plan_reply_stream_events

router = APIRouter()

TTS_CHUNK_TIMEOUT_SEC = 22.0
TTS_RETRY_PAUSE_SEC = 0.45


async def _stream_tts_chunk(websocket: WebSocket, chunk: str, lang: str, index: int) -> bool:
    """Stream one clause to the client. One retry on timeout/error (edge-tts flakes under load)."""

    async def _pump() -> None:
        async for audio_chunk in iter_tts_audio(chunk, lang):
            await websocket.send_bytes(audio_chunk)

    last_error = "Voice synthesis failed"
    for attempt in range(2):
        try:
            await asyncio.wait_for(_pump(), timeout=TTS_CHUNK_TIMEOUT_SEC)
            return True
        except asyncio.TimeoutError:
            last_error = "Voice synthesis timed out for this phrase"
        except Exception as exc:
            last_error = f"Voice synthesis failed: {exc}"
        if attempt == 0:
            await asyncio.sleep(TTS_RETRY_PAUSE_SEC)

    await websocket.send_json(
        {
            "type": "tts_error",
            "index": index,
            "message": last_error,
        }
    )
    return False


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

            use_tool_agent = ordering_agent_enabled()
            if not use_tool_agent and graph is None:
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

            response: dict[str, Any] | None = None
            try:
                if use_tool_agent:
                    recorded_steps: list[tuple[str, str]] = []

                    def _on_step(step_id: str, label: str) -> None:
                        recorded_steps.append((step_id, label))

                    def _run_turn() -> dict[str, Any]:
                        db_turn = SessionLocal()
                        try:
                            return run_ordering_turn(
                                db_turn,
                                session_id=payload.session_id,
                                message=payload.message,
                                channel=payload.channel,
                                reply_language=payload.reply_language,
                                on_step=_on_step,
                            )
                        finally:
                            db_turn.close()

                    await websocket.send_json(
                        {
                            "type": "step",
                            "id": "thinking",
                            "label": "Understanding what you need",
                            "status": "active",
                        }
                    )
                    response = await asyncio.to_thread(_run_turn)
                    await websocket.send_json(
                        {
                            "type": "step",
                            "id": "thinking",
                            "label": "Understanding what you need",
                            "status": "done",
                        }
                    )
                    for step_id, label in recorded_steps:
                        if step_id == "thinking":
                            continue
                        await websocket.send_json(
                            {"type": "step", "id": step_id, "label": label, "status": "active"}
                        )
                        await websocket.send_json(
                            {"type": "step", "id": step_id, "label": label, "status": "done"}
                        )
                else:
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
                        if kind != "node":
                            if kind == "final":
                                final_values = data if isinstance(data, dict) else {}
                            continue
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
                        await websocket.send_json(
                            {"type": "error", "message": "Agent produced no result"}
                        )
                        continue
                    response = _response_from_graph(final_values, payload.session_id)
            except Exception as exc:
                await websocket.send_json(
                    {
                        "type": "error",
                        "message": "Unable to process chat turn",
                        "detail": str(exc),
                    }
                )
                continue

            if not response:
                await websocket.send_json({"type": "error", "message": "Agent produced no result"})
                continue

            reply_text = (response.get("reply_text") or "").strip()
            lang = _tts_lang_tag(payload.reply_language)

            meta = {k: v for k, v in response.items() if k != "reply_text"}
            meta["reply_text"] = ""
            await websocket.send_json({"type": "reply_meta", **meta})

            # Text-first plan: all text_chunk → stream_end → reply → then TTS.
            # Never gate the next text_chunk on TTS (that left the UI on 1–2 phrases
            # for 25–30s while a fallback spoke the full menu).
            channel = "voice" if payload.channel == "voice" else "text"
            planned = plan_reply_stream_events(
                reply_text,
                channel=channel,
                lang=lang,
                response=response,
            )
            use_synced_voice = any(e.get("type") == "tts_synthesize" for e in planned)

            for event in planned:
                et = event.get("type")
                if et == "tts_chunk_end":
                    # Emitted by the synthesizer step so begin/end stay paired.
                    continue
                if et == "tts_synthesize":
                    index = int(event.get("index") or 0)
                    if index > 0:
                        await asyncio.sleep(TTS_RETRY_PAUSE_SEC)
                    ok = await _stream_tts_chunk(
                        websocket,
                        str(event.get("text") or ""),
                        str(event.get("lang") or lang),
                        index,
                    )
                    if not ok:
                        # Text + reply already sent; stop further TTS only.
                        break
                    await websocket.send_json({"type": "tts_chunk_end", "index": index})
                    continue
                await websocket.send_json(event)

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
                            **(
                                {"failure_category": failure_category}
                                if failure_category
                                else {}
                            ),
                        },
                        passed=response["evaluation"].get("passed", True)
                        and failure_category is None,
                    )
                )
                db.commit()
            finally:
                db.close()

            if payload.channel == "voice" and reply_text and not use_synced_voice:
                await websocket.send_json({"type": "tts_begin", "lang": lang})
                try:
                    ok = await _stream_tts_chunk(websocket, reply_text, lang, 0)
                    if not ok:
                        await websocket.send_json(
                            {
                                "type": "tts_error",
                                "message": "Voice synthesis failed",
                            }
                        )
                except Exception as exc:
                    await websocket.send_json(
                        {
                            "type": "tts_error",
                            "message": f"Voice synthesis failed: {exc}",
                        }
                    )
                await websocket.send_json({"type": "tts_end"})

            await websocket.send_json({"type": "done"})
    except WebSocketDisconnect:
        return
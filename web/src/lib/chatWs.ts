import type { ChatRequest, ChatResponse } from "@/types/customer";
import { API_BASE_URL } from "@/lib/api";

export type AgentActivityStep = {
  id: string;
  label: string;
  status: "active" | "done";
};

export type ChatWsHandlers = {
  onStep?: (step: AgentActivityStep) => void;
  onReply?: (response: ChatResponse) => void;
  onTtsBegin?: (lang: string) => void;
  onTtsEnd?: () => void;
};

function wsBaseUrl(): string {
  const base = API_BASE_URL.replace(/\/$/, "");
  if (base.startsWith("https://")) return base.replace(/^https/, "wss");
  if (base.startsWith("http://")) return base.replace(/^http/, "ws");
  return `ws://${base}`;
}

export function sendChatWebSocket(
  payload: ChatRequest,
  handlers: ChatWsHandlers = {}
): Promise<ChatResponse> {
  return new Promise((resolve, reject) => {
    const ws = new WebSocket(`${wsBaseUrl()}/ws/chat`);
    let lastReply: ChatResponse | null = null;
    let settled = false;

    const finish = (err?: string) => {
      if (settled) return;
      settled = true;
      try {
        ws.close();
      } catch {
        // ignore
      }
      if (err) reject(new Error(err));
      else if (lastReply) resolve(lastReply);
      else reject(new Error("Chat finished without a reply"));
    };

    ws.onopen = () => {
      ws.send(JSON.stringify({ type: "chat", ...payload }));
    };

    ws.onmessage = (ev) => {
      if (typeof ev.data !== "string") return;
      let msg: Record<string, unknown>;
      try {
        msg = JSON.parse(ev.data) as Record<string, unknown>;
      } catch {
        return;
      }

      switch (msg.type) {
        case "step":
          handlers.onStep?.({
            id: String(msg.id ?? ""),
            label: String(msg.label ?? ""),
            status: (msg.status as "active" | "done") ?? "active",
          });
          break;
        case "reply": {
          const { type: _type, ...rest } = msg;
          lastReply = rest as ChatResponse;
          handlers.onReply?.(lastReply);
          break;
        }
        case "tts_begin":
          handlers.onTtsBegin?.(String(msg.lang ?? "ur-PK"));
          break;
        case "tts_end":
          handlers.onTtsEnd?.();
          break;
        case "done":
          finish();
          break;
        case "error":
          finish(String(msg.message ?? "WebSocket chat failed"));
          break;
        default:
          break;
      }
    };

    ws.onerror = () => finish("WebSocket connection failed");
    ws.onclose = () => {
      if (!settled) finish("WebSocket closed unexpectedly");
    };
  });
}
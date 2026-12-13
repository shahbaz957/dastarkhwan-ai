"use client";

import Link from "next/link";
import { FormEvent, useState } from "react";
import { usePathname } from "next/navigation";
import {
  AgentChatResponse,
  executeAdminAgentAction,
  sendAdminAgentChat,
} from "@/lib/admin-api";
import { StatusBadge } from "./AdminUI";

type PopupMessage = {
  id: string;
  role: "admin" | "agent";
  text: string;
  response?: AgentChatResponse;
  executed?: string;
};

export function AdminCopilotWidget() {
  const pathname = usePathname();
  const [open, setOpen] = useState(false);
  const [input, setInput] = useState("");
  const [sending, setSending] = useState(false);
  const [busyId, setBusyId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [messages, setMessages] = useState<PopupMessage[]>([
    {
      id: "init",
      role: "agent",
      text: "Ask me anything about orders, stock, deals, or failures.",
    },
  ]);

  if (pathname === "/admin/agent" || pathname.startsWith("/admin/login")) {
    return null;
  }

  async function handleSend(e: FormEvent) {
    e.preventDefault();
    const trimmed = input.trim();
    if (!trimmed || sending) return;
    setError(null);
    setInput("");
    setMessages((prev) => [
      ...prev,
      { id: `u_${Date.now()}`, role: "admin", text: trimmed },
    ]);
    setSending(true);
    try {
      const res = await sendAdminAgentChat(trimmed);
      setMessages((prev) => [
        ...prev,
        {
          id: `a_${Date.now()}`,
          role: "agent",
          text: res.reply,
          response: res,
        },
      ]);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Agent request failed");
    } finally {
      setSending(false);
    }
  }

  async function handleApprove(msg: PopupMessage) {
    const pending = msg.response?.pending_action;
    if (!pending || pending.blocked) return;
    setBusyId(msg.id);
    setError(null);
    try {
      await executeAdminAgentAction(pending.action_type, pending.payload);
      setMessages((prev) =>
        prev.map((m) =>
          m.id === msg.id ? { ...m, executed: `Done: ${pending.label}` } : m
        )
      );
    } catch (err) {
      setError(err instanceof Error ? err.message : "Action failed");
    } finally {
      setBusyId(null);
    }
  }

  return (
    <div className="fixed bottom-5 right-5 z-50 flex flex-col items-end gap-3">
      {open && (
        <div className="admin-card w-[min(92vw,24rem)] shadow-xl flex flex-col overflow-hidden">
          <div className="flex items-center justify-between gap-2 px-4 py-3 border-b border-admin-border bg-admin-surface-muted">
            <div>
              <p className="text-sm font-bold text-admin-text">AI Copilot</p>
              <Link
                href="/admin/agent"
                className="text-xs font-semibold text-admin-brand hover:underline"
              >
                Open full workspace →
              </Link>
            </div>
            <button
              type="button"
              onClick={() => setOpen(false)}
              aria-label="Close AI Copilot"
              className="cursor-pointer rounded-md px-2 py-1 text-base font-bold text-admin-text-muted hover:bg-admin-surface"
            >
              ×
            </button>
          </div>

          <div className="p-3 space-y-2.5 max-h-80 overflow-y-auto bg-admin-surface">
            {messages.map((m) => (
              <div
                key={m.id}
                className={`rounded-md border p-2.5 text-sm space-y-2 ${
                  m.role === "admin"
                    ? "bg-admin-surface-muted border-admin-border ml-6"
                    : "bg-admin-surface border-admin-border mr-3"
                }`}
              >
                <div className="flex flex-wrap items-center gap-1.5">
                  <span className="text-[11px] font-bold uppercase text-admin-text-muted">
                    {m.role === "admin"
                      ? "You"
                      : m.response?.agent_name || "Supervisor"}
                  </span>
                  {m.response?.tools_called?.slice(0, 2).map((tool) => (
                    <StatusBadge key={tool} label={tool} tone="info" />
                  ))}
                </div>
                <p className="text-admin-text">{m.text}</p>
                {m.executed ? (
                  <p className="text-xs font-semibold text-admin-success-text">
                    {m.executed}
                  </p>
                ) : (
                  m.response?.pending_action && (
                    <div className="pt-1">
                      {m.response.pending_action.blocked ? (
                        <Link
                          href="/admin/agent"
                          className="admin-btn-secondary inline-block text-xs py-1 px-2.5"
                        >
                          Resolve Stock in Copilot →
                        </Link>
                      ) : (
                        <button
                          type="button"
                          onClick={() => handleApprove(m)}
                          disabled={busyId === m.id}
                          className="admin-btn-primary cursor-pointer text-xs py-1 px-2.5"
                        >
                          {busyId === m.id
                            ? "Running..."
                            : m.response.pending_action.label}
                        </button>
                      )}
                    </div>
                  )
                )}
              </div>
            ))}
            {error && (
              <p className="text-xs font-semibold text-admin-danger-text">
                {error}
              </p>
            )}
          </div>

          <form
            onSubmit={handleSend}
            className="p-3 border-t border-admin-border bg-admin-surface flex gap-2"
          >
            <input
              type="text"
              value={input}
              onChange={(e) => setInput(e.target.value)}
              placeholder="Ask AI Copilot..."
              className="flex-1 min-w-0 rounded-md border border-admin-border bg-admin-surface px-3 py-1.5 text-sm"
            />
            <button
              type="submit"
              disabled={sending}
              className="admin-btn-primary cursor-pointer text-sm py-1.5 px-3"
            >
              {sending ? "..." : "Send"}
            </button>
          </form>
        </div>
      )}

      <div className="group relative flex items-center">
        {!open && (
          <span className="pointer-events-none mr-3 hidden sm:inline-block rounded-md border border-admin-border bg-admin-surface px-2.5 py-1 text-xs font-semibold text-admin-text shadow-md opacity-0 translate-x-1 group-hover:opacity-100 group-hover:translate-x-0 transition-all duration-200 whitespace-nowrap">
            AI Copilot
          </span>
        )}
        <button
          type="button"
          onClick={() => setOpen((v) => !v)}
          aria-label="Toggle AI Copilot"
          title="AI Copilot"
          className="cursor-pointer h-14 w-14 rounded-full bg-admin-brand text-white shadow-lg ring-4 ring-admin-brand/20 flex items-center justify-center hover:scale-105 hover:shadow-xl active:scale-95 transition-all duration-200"
        >
          {open ? (
            <svg
              className="h-6 w-6"
              viewBox="0 0 24 24"
              fill="none"
              stroke="currentColor"
              strokeWidth="2.2"
              strokeLinecap="round"
              strokeLinejoin="round"
              aria-hidden="true"
            >
              <path d="M18 6 6 18" />
              <path d="m6 6 12 12" />
            </svg>
          ) : (
            <svg
              className="h-6 w-6"
              viewBox="0 0 24 24"
              fill="none"
              stroke="currentColor"
              strokeWidth="2"
              strokeLinecap="round"
              strokeLinejoin="round"
              aria-hidden="true"
            >
              <path d="M12 3l1.9 4.6L18.5 9.5l-4.6 1.9L12 16l-1.9-4.6L5.5 9.5l4.6-1.9L12 3z" />
              <path d="M5 19l1-2.5L8.5 15.5 6 14.5 5 12l-1 2.5-2.5 1 2.5 1L5 19z" />
              <path d="M19 20l.8-1.7 1.7-.8-1.7-.8L19 15l-.8 1.7-1.7.8 1.7.8L19 20z" />
            </svg>
          )}
        </button>
      </div>
    </div>
  );
}

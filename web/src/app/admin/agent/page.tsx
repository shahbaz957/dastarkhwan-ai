"use client";

import { FormEvent, useCallback, useEffect, useRef, useState } from "react";
import {
  adjustInventory,
  AgentChatResponse,
  AuditLogRecord,
  createPurchaseOrder,
  DealProposal,
  executeAdminAgentAction,
  getAuditLogs,
  recheckDealStock,
  sendAdminAgentChat,
  speakAdminReply,
  transcribeAdminVoice,
  undoAuditLog,
} from "@/lib/admin-api";
import { PageHeader, StatusBadge } from "../_components/AdminUI";

type ChatEntry = {
  id: string;
  role: "admin" | "agent";
  text: string;
  response?: AgentChatResponse;
  deal?: DealProposal;
  executed?: string;
};

function renderInlineBold(text: string) {
  const parts = text.split(/(\*\*[^*]+\*\*)/g);
  return parts.map((part, idx) =>
    part.startsWith("**") && part.endsWith("**") ? (
      <strong key={idx} className="font-bold text-admin-text">
        {part.slice(2, -2)}
      </strong>
    ) : (
      <span key={idx}>{part}</span>
    )
  );
}

function FormattedReply({ text }: { text: string }) {
  const lines = text.split("\n");
  const blocks: React.ReactNode[] = [];
  let i = 0;

  while (i < lines.length) {
    const line = lines[i].trim();
    // Markdown table block
    if (
      line.startsWith("|") &&
      line.endsWith("|") &&
      i + 1 < lines.length &&
      lines[i + 1].trim().startsWith("|") &&
      lines[i + 1].includes("---")
    ) {
      const headers = line
        .slice(1, -1)
        .split("|")
        .map((c) => c.trim());
      i += 2; // skip header + separator
      const rows: string[][] = [];
      while (i < lines.length && lines[i].trim().startsWith("|")) {
        rows.push(
          lines[i]
            .trim()
            .slice(1, -1)
            .split("|")
            .map((c) => c.trim())
        );
        i++;
      }
      blocks.push(
        <div key={`tbl_${i}`} className="overflow-x-auto rounded-md border border-admin-border my-2">
          <table className="w-full text-left border-collapse text-sm">
            <thead>
              <tr className="bg-admin-surface-muted border-b border-admin-border">
                {headers.map((h, hi) => (
                  <th key={hi} className="px-3 py-2 font-bold text-admin-text">
                    {renderInlineBold(h)}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody className="divide-y divide-admin-border">
              {rows.map((r, ri) => (
                <tr key={ri}>
                  {r.map((cell, ci) => (
                    <td key={ci} className="px-3 py-2 text-admin-text">
                      {renderInlineBold(cell)}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      );
      continue;
    }

    if (!line) {
      blocks.push(<div key={`sp_${i}`} className="h-1.5" />);
    } else if (line.startsWith("- ") || line.startsWith("* ")) {
      blocks.push(
        <p key={`li_${i}`} className="text-base text-admin-text pl-3">
          • {renderInlineBold(line.slice(2))}
        </p>
      );
    } else {
      blocks.push(
        <p key={`p_${i}`} className="text-base text-admin-text">
          {renderInlineBold(line)}
        </p>
      );
    }
    i++;
  }

  return <div className="space-y-1">{blocks}</div>;
}

const QUICK_PROMPTS = [
  {
    label: "Boost revenue deals",
    prompt: "Revenue is down today, make combo deals to boost sales",
  },
  {
    label: "Low stock & draft PO",
    prompt: "Check low stock ingredients and draft a purchase order",
  },
  {
    label: "Kitchen load",
    prompt: "How is the kitchen load right now?",
  },
  {
    label: "Failed chats & aliases",
    prompt: "Show failed AI chats and missing alias suggestions",
  },
  {
    label: "Daily briefing",
    prompt: "Give me today's briefing",
  },
];

export default function AdminAgentPage() {
  const [messages, setMessages] = useState<ChatEntry[]>([
    {
      id: "welcome",
      role: "agent",
      text: "Hello! I am your multi-agent Manager Copilot (Kitchen Ops, Inventory & Purchasing, Menu & Pricing, Analytics & QA, Revenue Booster). Ask a question or give a command.",
    },
  ]);
  const [input, setInput] = useState("");
  const [sending, setSending] = useState(false);
  const [busyKey, setBusyKey] = useState<string | null>(null);
  const [logs, setLogs] = useState<AuditLogRecord[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [recording, setRecording] = useState(false);
  const [transcribing, setTranscribing] = useState(false);
  const [speakReplies, setSpeakReplies] = useState(false);
  const mediaRecorderRef = useRef<MediaRecorder | null>(null);
  const chunksRef = useRef<BlobPart[]>([]);
  const audioCtxRef = useRef<AudioContext | null>(null);
  const rafRef = useRef<number | null>(null);
  const maxTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const bottomRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages]);

  const loadLogs = useCallback(async () => {
    try {
      const res = await getAuditLogs();
      setLogs(res.logs.slice(0, 10));
    } catch {
      // non-fatal
    }
  }, []);

  useEffect(() => {
    loadLogs();
  }, [loadLogs]);

  async function sendPrompt(text: string) {
    const trimmed = text.trim();
    if (!trimmed || sending) return;
    setError(null);
    setInput("");
    const userMsg: ChatEntry = {
      id: `u_${Date.now()}`,
      role: "admin",
      text: trimmed,
    };
    setMessages((prev) => [...prev, userMsg]);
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
          deal: res.deal_proposal,
        },
      ]);
      if (speakReplies && res.reply) {
        speakAdminReply(res.reply, "en")
          .then((blob) => {
            const url = URL.createObjectURL(blob);
            const audio = new Audio(url);
            audio.onended = () => URL.revokeObjectURL(url);
            audio.play().catch(() => {});
          })
          .catch(() => {});
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Agent request failed");
    } finally {
      setSending(false);
    }
  }

  function cleanupAudioMonitor() {
    if (rafRef.current !== null) {
      cancelAnimationFrame(rafRef.current);
      rafRef.current = null;
    }
    if (maxTimerRef.current) {
      clearTimeout(maxTimerRef.current);
      maxTimerRef.current = null;
    }
    if (audioCtxRef.current) {
      audioCtxRef.current.close().catch(() => {});
      audioCtxRef.current = null;
    }
  }

  useEffect(() => {
    return () => {
      cleanupAudioMonitor();
      if (mediaRecorderRef.current?.state === "recording") {
        mediaRecorderRef.current.stop();
      }
    };
  }, []);

  async function toggleVoiceRecording() {
    if (recording) {
      cleanupAudioMonitor();
      if (mediaRecorderRef.current?.state === "recording") {
        mediaRecorderRef.current.stop();
      }
      setRecording(false);
      return;
    }
    setError(null);
    if (typeof navigator === "undefined" || !navigator.mediaDevices?.getUserMedia) {
      setError("Microphone is not supported in this browser.");
      return;
    }
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      const recorder = new MediaRecorder(stream);
      chunksRef.current = [];
      recorder.ondataavailable = (ev) => {
        if (ev.data.size > 0) chunksRef.current.push(ev.data);
      };
      recorder.onstop = async () => {
        cleanupAudioMonitor();
        setRecording(false);
        stream.getTracks().forEach((t) => t.stop());
        const blob = new Blob(chunksRef.current, { type: "audio/webm" });
        if (blob.size < 600) return;
        setTranscribing(true);
        try {
          const { text } = await transcribeAdminVoice(blob, "en");
          if (text?.trim()) {
            await sendPrompt(text.trim());
          } else {
            setError("Could not hear speech clearly — please try again.");
          }
        } catch (err) {
          setError(err instanceof Error ? err.message : "Voice transcription failed");
        } finally {
          setTranscribing(false);
        }
      };

      // Automatic silence detection: stop & send ~1.5s after you finish speaking
      try {
        const AudioCtx = window.AudioContext || (window as unknown as { webkitAudioContext: typeof AudioContext }).webkitAudioContext;
        const audioCtx = new AudioCtx();
        const source = audioCtx.createMediaStreamSource(stream);
        const analyser = audioCtx.createAnalyser();
        analyser.fftSize = 512;
        source.connect(analyser);
        audioCtxRef.current = audioCtx;

        const data = new Uint8Array(analyser.fftSize);
        let hasSpoken = false;
        let lastVoiceAt = Date.now();
        const SPEECH_THRESHOLD = 0.03;
        const SILENCE_TIMEOUT_MS = 1500;

        const monitor = () => {
          if (recorder.state !== "recording") return;
          analyser.getByteTimeDomainData(data);
          let sum = 0;
          for (let i = 0; i < data.length; i++) {
            const v = (data[i] - 128) / 128;
            sum += v * v;
          }
          const rms = Math.sqrt(sum / data.length);
          if (rms > SPEECH_THRESHOLD) {
            hasSpoken = true;
            lastVoiceAt = Date.now();
          } else if (hasSpoken && Date.now() - lastVoiceAt > SILENCE_TIMEOUT_MS) {
            recorder.stop();
            return;
          }
          rafRef.current = requestAnimationFrame(monitor);
        };
        rafRef.current = requestAnimationFrame(monitor);
      } catch {
        // Fallback: manual stop button still works if Web Audio API is unavailable
      }

      maxTimerRef.current = setTimeout(() => {
        if (recorder.state === "recording") recorder.stop();
      }, 15000);

      mediaRecorderRef.current = recorder;
      recorder.start();
      setRecording(true);
    } catch {
      cleanupAudioMonitor();
      setError("Microphone permission denied.");
    }
  }

  function handleSubmit(e: FormEvent) {
    e.preventDefault();
    sendPrompt(input);
  }

  async function handleApproveAction(entry: ChatEntry) {
    const pending = entry.response?.pending_action;
    if (!pending) return;
    const payload =
      pending.action_type === "publish_deal" && entry.deal
        ? (entry.deal as unknown as Record<string, unknown>)
        : pending.payload;
    setBusyKey(entry.id);
    setError(null);
    try {
      await executeAdminAgentAction(pending.action_type, payload);
      setMessages((prev) =>
        prev.map((m) =>
          m.id === entry.id ? { ...m, executed: `Approved & executed: ${pending.label}` } : m
        )
      );
      await loadLogs();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Action failed");
    } finally {
      setBusyKey(null);
    }
  }

  async function handleAddStockAndRecheck(entry: ChatEntry, ingredientId: string, qty: number) {
    if (!entry.deal) return;
    setBusyKey(`${entry.id}_${ingredientId}`);
    setError(null);
    try {
      await adjustInventory(ingredientId, { type: "in", qty });
      const refreshed = await recheckDealStock({
        item_ids: entry.deal.item_ids,
        name: entry.deal.name,
        discount_pct: entry.deal.discount_pct,
      });
      setMessages((prev) =>
        prev.map((m) =>
          m.id === entry.id
            ? {
                ...m,
                deal: refreshed,
                response: m.response
                  ? {
                      ...m.response,
                      deal_proposal: refreshed,
                      pending_action: m.response.pending_action
                        ? {
                            ...m.response.pending_action,
                            blocked: !refreshed.ready_to_publish,
                            label: refreshed.ready_to_publish
                              ? `Approve & Publish '${refreshed.name}' (Rs. ${refreshed.deal_price})`
                              : `Publish '${refreshed.name}' (Blocked — fix stock first)`,
                          }
                        : null,
                    }
                  : undefined,
              }
            : m
        )
      );
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to restock");
    } finally {
      setBusyKey(null);
    }
  }

  async function handleDraftPo(ingredientId: string) {
    setBusyKey(`po_${ingredientId}`);
    setError(null);
    try {
      const po = await createPurchaseOrder({ ingredient_id: ingredientId });
      setMessages((prev) => [
        ...prev,
        {
          id: `sys_${Date.now()}`,
          role: "agent",
          text: `Drafted purchase order #${po.purchase_order_id} for ${ingredientId}. You can approve it in Purchase Orders.`,
        },
      ]);
      await loadLogs();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to draft PO");
    } finally {
      setBusyKey(null);
    }
  }

  async function handleSwapItem(entry: ChatEntry, oldItemId: string, newItemId: string) {
    if (!entry.deal) return;
    setBusyKey(`${entry.id}_swap_${newItemId}`);
    setError(null);
    try {
      const nextIds = entry.deal.item_ids.map((id) => (id === oldItemId ? newItemId : id));
      const refreshed = await recheckDealStock({
        item_ids: nextIds,
        name: entry.deal.name,
        discount_pct: entry.deal.discount_pct,
      });
      setMessages((prev) =>
        prev.map((m) =>
          m.id === entry.id
            ? {
                ...m,
                deal: refreshed,
                response: m.response
                  ? {
                      ...m.response,
                      deal_proposal: refreshed,
                      pending_action: m.response.pending_action
                        ? {
                            ...m.response.pending_action,
                            blocked: !refreshed.ready_to_publish,
                            label: refreshed.ready_to_publish
                              ? `Approve & Publish '${refreshed.name}' (Rs. ${refreshed.deal_price})`
                              : `Publish '${refreshed.name}' (Blocked — fix stock first)`,
                          }
                        : null,
                    }
                  : undefined,
              }
            : m
        )
      );
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to swap item");
    } finally {
      setBusyKey(null);
    }
  }

  async function handleUndo(logId: number) {
    setBusyKey(`undo_${logId}`);
    setError(null);
    try {
      await undoAuditLog(logId);
      await loadLogs();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Undo failed");
    } finally {
      setBusyKey(null);
    }
  }

  return (
    <div className="space-y-4">
      <PageHeader
        title="AI Manager Copilot"
        subtitle="Multi-agent assistant with tool-call visibility, voice commands, stock safety gates, and human approval"
        action={
          <button
            type="button"
            onClick={() => setSpeakReplies((v) => !v)}
            className={`${speakReplies ? "admin-btn-primary" : "admin-btn-secondary"} cursor-pointer text-sm py-2 px-3`}
          >
            {speakReplies ? "Voice Reply: ON" : "Voice Reply: OFF"}
          </button>
        }
      />

      <div className="flex items-center gap-2 overflow-x-auto pb-1">
        {QUICK_PROMPTS.map((q) => (
          <button
            key={q.label}
            type="button"
            onClick={() => sendPrompt(q.prompt)}
            disabled={sending}
            className="admin-btn-secondary cursor-pointer whitespace-nowrap text-xs py-1.5 px-3"
          >
            {q.label}
          </button>
        ))}
      </div>

      {error && (
        <div className="rounded-md border border-admin-danger-border bg-admin-danger-bg px-4 py-3 text-sm font-semibold text-admin-danger-text">
          {error}
        </div>
      )}

      <div className="grid grid-cols-1 xl:grid-cols-3 gap-5 items-start">
        <section className="xl:col-span-2 admin-card flex flex-col h-[calc(100vh-16rem)] min-h-[420px]">
          <div className="p-4 space-y-3 flex-1 overflow-y-auto">
            {messages.map((entry) => (
              <div
                key={entry.id}
                className={`rounded-md border p-3.5 space-y-2.5 ${
                  entry.role === "admin"
                    ? "bg-admin-surface-muted border-admin-border ml-8"
                    : "bg-admin-surface border-admin-border mr-2"
                }`}
              >
                <div className="flex flex-wrap items-center gap-1.5">
                  <span className="text-xs font-bold uppercase text-admin-text-muted">
                    {entry.role === "admin" ? "You" : entry.response?.agent_name || "Supervisor"}
                  </span>
                  {entry.response?.tools_called?.map((tool) => (
                    <span
                      key={tool}
                      className="inline-flex items-center rounded border border-admin-info-border bg-admin-info-bg px-2 py-0.5 text-[11px] font-semibold text-admin-info-text"
                    >
                      {tool.replace(/_/g, " ")}
                    </span>
                  ))}
                </div>

                <FormattedReply text={entry.text} />

                {entry.response?.steps && entry.response.steps.length > 0 && (
                  <p className="text-xs text-admin-text-muted">
                    Thinking: {entry.response.steps.join(" → ")}
                  </p>
                )}

                {entry.response?.deal_proposals && entry.response.deal_proposals.length > 1 && !entry.executed && (
                  <div className="space-y-2 pt-1">
                    <p className="text-xs font-bold uppercase text-admin-text-muted">
                      Choose a Combo Deal Option ({entry.response.deal_proposals.length})
                    </p>
                    <div className="grid grid-cols-1 sm:grid-cols-3 gap-2">
                      {entry.response.deal_proposals.map((opt) => {
                        const selected = entry.deal?.id === opt.id;
                        return (
                          <button
                            key={opt.id}
                            type="button"
                            onClick={() =>
                              setMessages((prev) =>
                                prev.map((m) =>
                                  m.id === entry.id
                                    ? {
                                        ...m,
                                        deal: opt,
                                        response: m.response
                                          ? {
                                              ...m.response,
                                              deal_proposal: opt,
                                              pending_action: m.response.pending_action
                                                ? {
                                                    ...m.response.pending_action,
                                                    blocked: !opt.ready_to_publish,
                                                    label: opt.ready_to_publish
                                                      ? `Approve & Publish '${opt.name}' (Rs. ${opt.deal_price})`
                                                      : `Publish '${opt.name}' (Blocked — fix stock first)`,
                                                  }
                                                : null,
                                            }
                                          : undefined,
                                      }
                                    : m
                                )
                              )
                            }
                            className={`cursor-pointer text-left rounded-md border p-2.5 transition-colors ${
                              selected
                                ? "border-admin-brand bg-admin-brand/10"
                                : "border-admin-border bg-admin-surface hover:bg-admin-surface-muted"
                            }`}
                          >
                            <p className="text-[11px] font-bold uppercase text-admin-brand">
                              {opt.strategy || "Option"}
                            </p>
                            <p className="text-sm font-bold text-admin-text mt-0.5">
                              {opt.name}
                            </p>
                            <p className="text-xs text-admin-text-muted">
                              Rs. {opt.deal_price} (save {opt.discount_pct}%)
                            </p>
                          </button>
                        );
                      })}
                    </div>
                  </div>
                )}

                {entry.deal && (
                  <div className="rounded-md border border-admin-border bg-admin-surface-muted p-4 space-y-3">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div>
                        <p className="text-lg font-bold text-admin-text">{entry.deal.name}</p>
                        <p className="text-sm text-admin-text-muted">
                          {entry.deal.items.map((i) => i.name).join(" + ")}
                        </p>
                      </div>
                      <StatusBadge
                        label={entry.deal.ready_to_publish ? "Stock Ready" : "Stock Blocked"}
                        tone={entry.deal.ready_to_publish ? "success" : "warn"}
                      />
                    </div>

                    <div className="flex flex-wrap gap-4 text-sm font-semibold text-admin-text">
                      <span>Normal: Rs. {entry.deal.normal_price}</span>
                      <span>Deal: Rs. {entry.deal.deal_price}</span>
                      <span>Save: {entry.deal.discount_pct}% (Rs. {entry.deal.savings})</span>
                      {entry.deal.current_aov > 0 && (
                        <span>
                          {entry.deal.projected_aov_lift >= 0
                            ? `AOV Lift: +Rs. ${entry.deal.projected_aov_lift}`
                            : `Avg Order: Rs. ${entry.deal.current_aov}`}
                        </span>
                      )}
                    </div>

                    {!entry.deal.ready_to_publish && entry.deal.stock_readiness.blockers.length > 0 && (
                      <div className="space-y-2 pt-2 border-t border-admin-border">
                        {entry.deal.stock_readiness.blockers.map((b, idx) => (
                          <div
                            key={`${b.ingredient_id || b.item_id}-${idx}`}
                            className="rounded-md border border-admin-warn-border bg-admin-warn-bg p-3 space-y-2"
                          >
                            <p className="text-sm font-semibold text-admin-warn-text">
                              {b.message}
                            </p>
                            <div className="flex flex-wrap gap-2">
                              {b.ingredient_id && (
                                <>
                                  <button
                                    type="button"
                                    onClick={() =>
                                      handleAddStockAndRecheck(
                                        entry,
                                        b.ingredient_id!,
                                        b.suggested_add_qty || 10
                                      )
                                    }
                                    disabled={busyKey === `${entry.id}_${b.ingredient_id}`}
                                    className="admin-btn-primary text-sm py-1.5 px-3"
                                  >
                                    Add +{b.suggested_add_qty || 10} {b.unit || "units"} Stock Now
                                  </button>
                                  <button
                                    type="button"
                                    onClick={() => handleDraftPo(b.ingredient_id!)}
                                    disabled={busyKey === `po_${b.ingredient_id}`}
                                    className="admin-btn-secondary text-sm py-1.5 px-3"
                                  >
                                    Draft Purchase Order
                                  </button>
                                </>
                              )}
                              {b.item_id &&
                                entry.deal!.stock_readiness.swap_candidates.slice(0, 2).map((cand) => (
                                  <button
                                    key={cand.item_id}
                                    type="button"
                                    onClick={() => handleSwapItem(entry, b.item_id!, cand.item_id)}
                                    disabled={busyKey === `${entry.id}_swap_${cand.item_id}`}
                                    className="admin-btn-secondary text-sm py-1.5 px-3"
                                  >
                                    Swap with {cand.name}
                                  </button>
                                ))}
                            </div>
                          </div>
                        ))}
                      </div>
                    )}
                  </div>
                )}

                {entry.executed ? (
                  <div className="rounded-md border border-admin-success-border bg-admin-success-bg px-3 py-2 text-sm font-semibold text-admin-success-text">
                    {entry.executed}
                  </div>
                ) : (
                  entry.response?.pending_action && (
                    <div className="flex flex-wrap items-center gap-3 pt-1">
                      <button
                        type="button"
                        onClick={() => handleApproveAction(entry)}
                        disabled={
                          busyKey === entry.id ||
                          entry.response.pending_action.blocked ||
                          (entry.deal ? !entry.deal.ready_to_publish : false)
                        }
                        className="admin-btn-primary text-sm py-2 px-4 disabled:opacity-50"
                      >
                        {busyKey === entry.id
                          ? "Running..."
                          : entry.response.pending_action.label}
                      </button>
                    </div>
                  )
                )}
              </div>
            ))}
            {sending && (
              <div className="rounded-md border border-admin-border bg-admin-surface p-3.5 mr-2 text-sm text-admin-text-muted animate-pulse">
                Supervisor is routing to specialist agent and calling tools...
              </div>
            )}
            <div ref={bottomRef} />
          </div>

          <div className="border-t border-admin-border p-3.5 space-y-2">
            {(recording || transcribing) && (
              <div
                className={`flex items-center justify-between gap-3 rounded-md border px-3 py-2 text-sm font-semibold ${
                  recording
                    ? "border-admin-danger-border bg-admin-danger-bg text-admin-danger-text"
                    : "border-admin-info-border bg-admin-info-bg text-admin-info-text"
                }`}
              >
                <div className="flex items-center gap-2.5">
                  {recording ? (
                    <>
                      <span className="relative flex h-2.5 w-2.5">
                        <span className="absolute inline-flex h-full w-full animate-ping rounded-full bg-admin-danger-text opacity-75" />
                        <span className="relative inline-flex h-2.5 w-2.5 rounded-full bg-admin-danger-text" />
                      </span>
                      <span>Listening... Speak your command</span>
                      <span className="inline-flex items-end gap-0.5 h-3.5">
                        <span className="w-1 h-2 bg-admin-danger-text rounded-sm animate-pulse" />
                        <span className="w-1 h-3.5 bg-admin-danger-text rounded-sm animate-pulse" />
                        <span className="w-1 h-1.5 bg-admin-danger-text rounded-sm animate-pulse" />
                      </span>
                    </>
                  ) : (
                    <span>Transcribing voice command...</span>
                  )}
                </div>
                {recording && (
                  <span className="text-xs font-normal">Auto-sends when you stop speaking</span>
                )}
              </div>
            )}

            <form
              onSubmit={handleSubmit}
              className="flex flex-col sm:flex-row gap-2.5"
            >
              <input
                type="text"
                value={input}
                onChange={(e) => setInput(e.target.value)}
                placeholder={
                  recording
                    ? "Microphone is ON — listening..."
                    : "Ask or tap mic e.g. 'Revenue is down, make combo deals'..."
                }
                className="flex-1 rounded-md border border-admin-border bg-admin-surface px-3.5 py-2 text-base"
              />
              <button
                type="button"
                onClick={toggleVoiceRecording}
                disabled={sending || transcribing}
                title={recording ? "Stop recording & send" : "Start voice command"}
                className={`cursor-pointer whitespace-nowrap inline-flex items-center justify-center gap-2 rounded-md border px-3.5 py-2 text-sm font-semibold transition-all ${
                  recording
                    ? "border-admin-danger-border bg-admin-danger-bg text-admin-danger-text ring-2 ring-admin-danger-border"
                    : "admin-btn-secondary"
                }`}
              >
                <svg
                  className={`h-4 w-4 ${recording ? "animate-pulse" : ""}`}
                  viewBox="0 0 24 24"
                  fill="none"
                  stroke="currentColor"
                  strokeWidth="2"
                  strokeLinecap="round"
                  strokeLinejoin="round"
                  aria-hidden="true"
                >
                  <path d="M12 2a3 3 0 0 0-3 3v7a3 3 0 0 0 6 0V5a3 3 0 0 0-3-3Z" />
                  <path d="M19 10v2a7 7 0 0 1-14 0v-2" />
                  <line x1="12" x2="12" y1="19" y2="22" />
                </svg>
                <span>
                  {transcribing ? "Transcribing..." : recording ? "Stop & Send" : "Voice"}
                </span>
              </button>
              <button
                type="submit"
                disabled={sending || transcribing}
                className="admin-btn-primary cursor-pointer"
              >
                {sending ? "Thinking..." : "Send"}
              </button>
            </form>
          </div>
        </section>

        <aside className="admin-card p-4 space-y-3 max-h-[calc(100vh-16rem)] overflow-y-auto">
          <h3 className="text-lg font-bold text-admin-text">Recent AI Audit Log</h3>
          {logs.length === 0 ? (
            <p className="text-sm text-admin-text-muted">
              Approved AI actions will appear here with 1-click Undo.
            </p>
          ) : (
            <ul className="space-y-3">
              {logs.map((log) => (
                <li
                  key={log.id}
                  className="rounded-md border border-admin-border bg-admin-surface-muted p-3 space-y-1.5"
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-xs font-bold text-admin-text uppercase">
                      {log.tool_name}
                    </span>
                    {log.undone ? (
                      <StatusBadge label="Undone" tone="neutral" />
                    ) : log.action !== "undo" ? (
                      <button
                        type="button"
                        onClick={() => handleUndo(log.id)}
                        disabled={busyKey === `undo_${log.id}`}
                        className="text-xs font-bold text-admin-brand hover:underline"
                      >
                        Undo
                      </button>
                    ) : null}
                  </div>
                  <p className="text-sm text-admin-text">{log.summary}</p>
                  <p className="text-xs text-admin-text-muted">
                    by {log.actor} • {log.agent_name || "Admin"}
                  </p>
                </li>
              ))}
            </ul>
          )}
        </aside>
      </div>
    </div>
  );
}

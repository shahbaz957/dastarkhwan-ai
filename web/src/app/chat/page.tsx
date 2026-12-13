"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import * as api from "@/lib/api";
import { useCustomer } from "@/context/CustomerContext";
import { AgentThinkingBubble } from "@/components/AgentThinkingBubble";
import { BrandLogo } from "@/components/BrandLogo";
import { ChatMessageBody } from "@/components/ChatMessageBody";
import { VoiceButtonSlot } from "@/components/VoiceButtonSlot";
import {
  readVoiceInputLang,
  readVoiceOutputLang,
  VOICE_INPUT_LANG_KEY,
  VOICE_INPUT_OPTIONS,
  VOICE_OUTPUT_LANG_KEY,
  VOICE_OUTPUT_OPTIONS,
  type VoiceInputLang,
  type VoiceOutputLang,
} from "@/features/voice/languagePrefs";

export default function ChatPage() {
  const {
    sessionId,
    messages,
    chatLoading,
    chatError,
    confirmError,
    agentSteps,
    agentTurnStartedAt,
    voiceActivityPhase,
    lastReplyText,
    lastReplySeq,
    sendChatMessage,
    startOrderEdit,
    handoffActive,
    handoffReason,
    needsConfirmation,
    etaMinutes,
    cart,
    trackedOrders,
    updateTrackedOrder,
  } = useCustomer();

  const [input, setInput] = useState("");

  const streamingAssistantId = useMemo(() => {
    if (!chatLoading || messages.length === 0) return null;
    const last = messages[messages.length - 1];
    return last?.role === "assistant" ? last.id : null;
  }, [chatLoading, messages]);
  const [speaking, setSpeaking] = useState(false);
  const [voiceInputLang, setVoiceInputLang] = useState<VoiceInputLang>("ur-PK");
  const [voiceOutputLang, setVoiceOutputLang] = useState<VoiceOutputLang>("ur-PK");

  useEffect(() => {
    setVoiceInputLang(readVoiceInputLang());
    setVoiceOutputLang(readVoiceOutputLang());
  }, []);
  const [voiceRatingNotice, setVoiceRatingNotice] = useState<string | null>(
    null
  );
  const [previewFailed, setPreviewFailed] = useState(false);
  const bottomRef = useRef<HTMLDivElement | null>(null);
  const searchParams = useSearchParams();
  const editOrderId = searchParams.get("edit_order");
  const editStartedRef = useRef<string | null>(null);

  useEffect(() => {
    if (!editOrderId || !sessionId) return;
    if (editStartedRef.current === editOrderId) return;
    editStartedRef.current = editOrderId;
    void startOrderEdit(editOrderId).catch(() => {
      editStartedRef.current = null;
    });
  }, [editOrderId, sessionId, startOrderEdit]);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, chatLoading]);

  useEffect(() => {
    if (voiceActivityPhase === "idle") setSpeaking(false);
  }, [voiceActivityPhase]);

  const handleVoiceRating = async (rating: number, tags: string[] = []) => {
    const targetOrder = trackedOrders[0];
    if (!targetOrder) {
      setVoiceRatingNotice(
        "Place an order first before submitting a voice rating."
      );
      return;
    }
    try {
      await api.submitFeedback({
        order_id: targetOrder.order_id,
        rating,
        tags,
      });
      updateTrackedOrder(targetOrder.order_id, { feedback_submitted: true });
      setVoiceRatingNotice(
        `Thanks! Voice rating (${rating}/5) saved for ${targetOrder.order_id}.`
      );
    } catch (err) {
      setVoiceRatingNotice(
        err instanceof Error ? err.message : "Could not submit voice rating."
      );
    }
  };

  const quickReplies = useMemo(() => {
    const lastBot = [...messages]
      .reverse()
      .find((m) => m.role === "assistant");

    if (!lastBot) {
      return [
        "ek chicken karahi half aur 2 naan",
        "Deal 2 with Pepsi instead of 7up, kam mirch",
        "karahi chahiye",
      ];
    }

    const txt = lastBot.text.toLowerCase();
    const chips: string[] = [];

    if (txt.includes("half") && txt.includes("full")) {
      chips.push("Half Karahi", "Full Karahi");
    }
    if (
      txt.includes("sold out") ||
      txt.includes("unavailable") ||
      txt.includes("instead") ||
      txt.includes("substitute")
    ) {
      chips.push(
        "Chicken Tikka instead",
        "Malai Boti instead",
        "Skip that item"
      );
    }
    if (txt.includes("spice") || txt.includes("mirch")) {
      chips.push("Kam mirch (Mild)", "Medium", "Spicy");
    }
    if (needsConfirmation) {
      chips.push("Yes, confirm order");
    }

    return chips;
  }, [messages, needsConfirmation]);

  const handleSend = async (e: React.FormEvent) => {
    e.preventDefault();
    const text = input.trim();
    if (!text || chatLoading) return;
    setInput("");
    await sendChatMessage(text, "text");
  };

  const totalQty = cart.items.reduce((sum, i) => sum + i.qty, 0);

  const agentBusy =
    chatLoading || agentSteps.some((s) => s.status === "active") || voiceActivityPhase !== "idle";

  const stateDot = agentBusy || speaking
    ? "bg-terracotta animate-pulse"
    : "bg-emerald-brand";

  const stateLabel =
    voiceActivityPhase === "playing" || speaking
      ? "Speaking..."
      : voiceActivityPhase === "preparing"
        ? "Voice prep…"
        : chatLoading
          ? "Thinking..."
          : agentSteps.length > 0
            ? "Working…"
            : "Ready";

  return (
    <div className="grid w-full grid-cols-1 gap-6 lg:grid-cols-12">
      {/* Main Chat Panel */}
      <div className="flex h-[74vh] flex-col overflow-hidden rounded-md border border-border-warm bg-surface shadow-sm sm:h-[78vh] lg:col-span-8">
        {/* Header */}
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-border-warm px-5 py-4">
          <div className="flex items-center gap-3">
            <BrandLogo variant="icon" className="h-10 w-10" />
            <div>
              <h1 className="text-sm font-bold text-ink sm:text-base">
                Dastarkhwan AI
              </h1>
              <p className="text-xs text-ink-muted">
                Your table-side ordering companion (English, Roman Urdu &amp;
                اردو)
              </p>
            </div>
          </div>

          <div className="flex flex-wrap items-center justify-end gap-2">
            <label className="flex items-center gap-1.5 text-[11px] font-medium text-ink-muted">
              I speak
              <select
                value={voiceInputLang}
                onChange={(e) => {
                  const v = e.target.value as VoiceInputLang;
                  setVoiceInputLang(v);
                  localStorage.setItem(VOICE_INPUT_LANG_KEY, v);
                }}
                className="h-8 rounded-md border border-border-warm bg-canvas px-2 text-xs font-semibold text-ink"
              >
                {VOICE_INPUT_OPTIONS.map((o) => (
                  <option key={o.value} value={o.value}>
                    {o.label}
                  </option>
                ))}
              </select>
            </label>
            <label className="flex items-center gap-1.5 text-[11px] font-medium text-ink-muted">
              Agent replies
              <select
                value={voiceOutputLang}
                onChange={(e) => {
                  const v = e.target.value as VoiceOutputLang;
                  setVoiceOutputLang(v);
                  localStorage.setItem(VOICE_OUTPUT_LANG_KEY, v);
                }}
                className="h-8 rounded-md border border-border-warm bg-canvas px-2 text-xs font-semibold text-ink"
              >
                {VOICE_OUTPUT_OPTIONS.map((o) => (
                  <option key={o.value} value={o.value}>
                    {o.label}
                  </option>
                ))}
              </select>
            </label>
            <span className="inline-flex items-center gap-1.5 rounded-md border border-border-warm bg-canvas px-3 py-1 text-xs font-semibold text-ink">
              <span className={`h-2 w-2 rounded-md ${stateDot}`} />
              {stateLabel}
            </span>
            {etaMinutes && (
              <span className="rounded-md bg-emerald-brand px-3.5 py-1 text-xs font-semibold text-white">
                ETA ~{etaMinutes} min
              </span>
            )}
          </div>
        </div>

        {/* Staff Handoff Banner */}
        {handoffActive && (
          <div className="flex items-center gap-2 border-b border-chat-info-border bg-chat-info-bg px-5 py-2.5 text-xs font-medium text-chat-info-text">
            <span className="font-bold">↗ Staff Handoff Active:</span>
            <span>
              {handoffReason ||
                "Staff ko bhej diya hai — connected with your full cart & chat."}
            </span>
          </div>
        )}

        {/* Voice Feedback Confirmation */}
        {voiceRatingNotice && (
          <div className="border-b border-emerald-brand/30 bg-success-soft px-5 py-2 text-xs font-semibold text-emerald-brand">
            {voiceRatingNotice}
          </div>
        )}

        {/* Message List */}
        <div className="flex-1 space-y-3.5 overflow-y-auto p-5">
          {messages.length === 0 && (
            <div className="max-w-lg rounded-md bg-surface-soft px-4 py-3.5 text-sm text-ink">
              <p className="font-medium">
                Assalam-o-alaikum! What sounds good today?
              </p>
              <p className="mt-1 text-xs text-ink-muted">
                I can help with the menu, spice level, deals, or a pickup time
                in English, Roman Urdu, or اردو.
              </p>
            </div>
          )}

          {messages.map((msg) => {
            const isUser = msg.role === "user";
            const isSystem = msg.role === "system";

            if (isSystem) {
              return (
                <div
                  key={msg.id}
                  className="rounded-md border border-emerald-brand/30 bg-success-soft px-4 py-2 text-center text-xs font-semibold text-emerald-brand"
                >
                  {msg.text}
                </div>
              );
            }

            return (
              <div
                key={msg.id}
                className={`flex flex-col ${
                  isUser ? "items-end" : "items-start"
                }`}
              >
                <div
                  className={`max-w-[85%] rounded-md px-4 py-3 text-sm leading-relaxed ${
                    isUser
                      ? "bg-terracotta text-white"
                      : "bg-surface-soft text-ink"
                  }`}
                >
                  <ChatMessageBody
                    text={msg.text}
                    role={isUser ? "user" : "assistant"}
                    tone={isUser ? "inverse" : "default"}
                    streaming={
                      !isUser &&
                      msg.id === streamingAssistantId &&
                      chatLoading
                    }
                  />

                  {isUser && (msg.channel === "voice" || msg.interrupted) && (
                    <span className="mt-2 inline-flex items-center gap-1 rounded-md bg-black/20 px-2.5 py-0.5 text-[10px] font-semibold tracking-wide uppercase text-white/95">
                      {msg.channel === "voice" ? "VOICE" : "TEXT"}
                      {msg.interrupted ? " · BARGE-IN" : ""}
                    </span>
                  )}
                </div>
              </div>
            );
          })}

          {(chatLoading ||
            agentSteps.length > 0 ||
            voiceActivityPhase !== "idle") && (
            <AgentThinkingBubble
              steps={agentSteps}
              startedAt={agentTurnStartedAt}
              voicePhase={voiceActivityPhase}
            />
          )}

          {(chatError || confirmError) && (
            <div className="rounded-md border border-danger-border bg-danger-soft px-4 py-2.5 text-xs font-semibold text-danger">
              {chatError || confirmError}
            </div>
          )}

          <div ref={bottomRef} />
        </div>

        {/* Clarification / Quick-Reply Pills */}
        {quickReplies.length > 0 && (
          <div className="flex flex-wrap gap-2 px-5 pb-3">
            {quickReplies.map((chip) => (
              <button
                key={chip}
                type="button"
                disabled={chatLoading}
                onClick={() => sendChatMessage(chip, "text")}
                className="rounded-md border border-border-warm bg-surface px-3.5 py-1.5 text-xs font-semibold text-terracotta transition-colors hover:border-terracotta hover:bg-brand-soft disabled:opacity-50"
              >
                {chip}
              </button>
            ))}
          </div>
        )}

        {/* Composer */}
        <form
          onSubmit={handleSend}
          className="flex flex-wrap items-center gap-2 border-t border-border-warm bg-surface p-3.5 sm:flex-nowrap"
        >
          <VoiceButtonSlot
            sessionId={sessionId}
            lastReplyText={lastReplyText}
            lastReplySeq={lastReplySeq}
            sttLang={voiceInputLang}
            ttsLang={voiceOutputLang}
            disabled={chatLoading}
            agentVoiceBusy={
              voiceActivityPhase === "preparing" ||
              voiceActivityPhase === "playing"
            }
            onSpeakingChange={setSpeaking}
            playReplyTts={false}
            onTranscript={(text, opts) =>
              sendChatMessage(text, "voice", opts)
            }
            onVoiceRating={handleVoiceRating}
          />

          <input
            type="text"
            value={input}
            onChange={(e) => setInput(e.target.value)}
            placeholder="Type in English, Roman Urdu or اردو..."
            dir="auto"
            style={{ unicodeBidi: "plaintext" }}
            className="h-10 min-w-0 flex-1 rounded-md border border-border-warm bg-canvas px-4 text-sm text-ink placeholder:text-ink-faint focus:border-terracotta focus:bg-surface focus:outline-none [text-align:start]"
          />

          <button
            type="submit"
            disabled={chatLoading || !input.trim()}
            className="h-10 rounded-md bg-ink px-5 text-xs font-semibold text-white transition-colors hover:bg-ink-hover disabled:opacity-45"
          >
            Send
          </button>
        </form>
      </div>

      {/* Right Sticky Live Cart Card */}
      <aside className="flex h-fit flex-col justify-between rounded-md border border-border-warm bg-surface p-6 shadow-sm lg:col-span-4">
        <div className="space-y-4">
          <div className="flex items-start justify-between">
            <div>
              <p className="text-[11px] font-bold tracking-wider uppercase text-terracotta">
                Live Cart
              </p>
              <h2 className="mt-0.5 font-sans text-2xl font-bold text-ink">
                Your order
              </h2>
            </div>
            <span className="rounded-md bg-surface-soft px-3 py-1 text-xs font-semibold text-ink-muted">
              {totalQty} {totalQty === 1 ? "item" : "items"}
            </span>
          </div>

          {!previewFailed && (
            <div className="overflow-hidden rounded-md border border-border-warm bg-surface-soft">
              <img
                src="/images/karahi.jpg"
                alt="Dastarkhwan signature dish"
                onError={() => setPreviewFailed(true)}
                className="h-36 w-full object-cover"
              />
            </div>
          )}

          {cart.items.length === 0 ? (
            <p className="rounded-md bg-canvas p-4 text-xs leading-relaxed text-ink-muted">
              Your cart is empty. Speak or type what you&apos;re craving and
              your items will appear here live.
            </p>
          ) : (
            <ul className="divide-y divide-border-warm">
              {cart.items.map((item, idx) => (
                <li
                  key={`${item.item_id || item.name}_${idx}`}
                  className="flex items-start justify-between gap-2 py-3 text-sm"
                >
                  <div>
                    <p className="font-semibold text-ink">
                      {item.qty} &times; {item.name}
                    </p>
                    {item.person_label && (
                      <p className="mt-0.5 text-xs text-ink-muted">
                        {item.person_label}
                      </p>
                    )}
                    {Object.keys(item.modifiers || {}).length > 0 && (
                      <p className="mt-0.5 text-xs text-ink-muted">
                        {Object.values(item.modifiers).join(" · ")}
                      </p>
                    )}
                  </div>
                  <span className="shrink-0 font-semibold tabular-nums text-ink">
                    Rs{" "}
                    {(
                      item.line_total ?? item.unit_price * item.qty
                    ).toLocaleString()}
                  </span>
                </li>
              ))}
            </ul>
          )}
        </div>

        <div className="mt-5 space-y-3 border-t border-border-warm pt-4">
          <div className="flex items-baseline justify-between">
            <span className="text-sm text-ink-muted">Estimated total</span>
            <span className="text-xl font-bold tabular-nums text-ink">
              Rs {cart.total.toLocaleString()}
            </span>
          </div>

          {etaMinutes && (
            <span className="inline-flex items-center gap-1.5 rounded-md bg-success-soft px-3 py-1 text-xs font-semibold text-emerald-brand">
              <span className="h-2 w-2 rounded-md bg-emerald-brand" />
              Ready in ~{etaMinutes} minutes
            </span>
          )}

          <div className="flex items-center gap-2 pt-1">
            <Link
              href="/checkout"
              className={`block flex-1 rounded-md py-3 text-center text-xs font-bold transition-colors ${
                cart.items.length === 0
                  ? "pointer-events-none bg-border-warm text-ink-faint"
                  : "bg-terracotta text-white hover:bg-terracotta-dark"
              }`}
            >
              Confirm order &rarr;
            </Link>
            <Link
              href="/cart"
              className="rounded-md border border-border-warm px-4 py-3 text-xs font-semibold text-ink hover:bg-canvas"
            >
              Edit
            </Link>
          </div>

          <p className="text-center text-[11px] text-ink-faint">
            Pickup or dine-in · pay at the restaurant
          </p>
        </div>
      </aside>
    </div>
  );
}
"use client";

import { Fragment, useEffect, useMemo, useRef, useState } from "react";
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
    startFreshSession,
    confirmLoading,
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

  const showAgentThinking =
    chatLoading ||
    agentSteps.length > 0 ||
    voiceActivityPhase !== "idle";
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
  const requestBusy = chatLoading || confirmLoading;
  const [newChatOpen, setNewChatOpen] = useState(false);
  const newChatDialog = useRef<HTMLDialogElement | null>(null);
  const keepChatButton = useRef<HTMLButtonElement | null>(null);
  const newChatTrigger = useRef<HTMLElement | null>(null);

  const resetChat = () => {
    if (requestBusy) return;
    startFreshSession();
    setInput("");
    setSpeaking(false);
    setVoiceRatingNotice(null);
    setNewChatOpen(false);
  };

  const handleNewChat = (event: React.MouseEvent<HTMLButtonElement>) => {
    if (requestBusy) return;
    if (messages.length > 0 || cart.items.length > 0 || handoffActive) {
      newChatTrigger.current = event.currentTarget;
      setNewChatOpen(true);
    } else {
      resetChat();
    }
  };

  useEffect(() => {
    const dialog = newChatDialog.current;
    if (!dialog) return;
    if (newChatOpen && !dialog.open) {
      dialog.showModal();
      keepChatButton.current?.focus();
    } else if (!newChatOpen && dialog.open) {
      dialog.close();
    }
  }, [newChatOpen]);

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
    if (!text || requestBusy || handoffActive) return;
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
      <dialog
        ref={newChatDialog}
        aria-labelledby="new-chat-title"
        aria-describedby="new-chat-description"
        onCancel={(event) => { event.preventDefault(); setNewChatOpen(false); }}
        onClose={() => {
          setNewChatOpen(false);
          if (newChatTrigger.current?.isConnected) newChatTrigger.current.focus();
        }}
        className="fixed inset-0 m-auto w-[calc(100%_-_2rem)] max-w-md overflow-hidden rounded-3xl border border-[#EAE2D6] bg-white p-0 text-[#1C1917] shadow-2xl backdrop:bg-black/40 backdrop:backdrop-blur-sm"
      >
        <div className="p-6 sm:p-7">
          <div className="flex items-start gap-4">
            <div className="flex h-12 w-12 shrink-0 items-center justify-center rounded-2xl bg-[#FAF2EA] text-[#C2410C]">
              <svg aria-hidden="true" className="h-6 w-6" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={1.8} strokeLinecap="round" strokeLinejoin="round">
                <path d="M20 11a8 8 0 1 0-3 6.2M20 5v6h-6M20 15v6m-3-3h6" />
              </svg>
            </div>
            <div className="flex-1">
              <h2 id="new-chat-title" className="font-serif text-2xl font-bold">Start a new chat?</h2>
              <p id="new-chat-description" className="mt-2 text-sm leading-relaxed text-[#6B6258]">
                Your current conversation and pending cart will be cleared. Previously placed orders will stay in My Orders.
              </p>
            </div>
            <button type="button" aria-label="Close dialog" onClick={() => setNewChatOpen(false)} className="rounded-full p-1 text-[#6B6258] hover:bg-[#FAF2EA] focus-visible:outline-2 focus-visible:outline-[#C2410C]">
              <svg aria-hidden="true" className="h-5 w-5" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={2} strokeLinecap="round"><path d="m6 6 12 12M18 6 6 18" /></svg>
            </button>
          </div>
          {cart.items.length > 0 && (
            <div className="mt-5 flex items-center justify-between gap-3 rounded-xl border border-[#EAE2D6] bg-[#FAF7F2] px-4 py-3 text-xs text-[#6B6258]">
              <span>Current cart · {totalQty} {totalQty === 1 ? "item" : "items"}</span>
              <strong className="text-[#1C1917]">Rs {cart.total.toLocaleString()}</strong>
            </div>
          )}
          <div className="mt-6 flex flex-wrap justify-end gap-2">
            <button ref={keepChatButton} type="button" onClick={() => setNewChatOpen(false)} className="rounded-full border border-[#EAE2D6] px-4 py-2.5 text-sm font-semibold hover:bg-[#FAF7F2] focus-visible:outline-2 focus-visible:outline-[#C2410C]">Keep current chat</button>
            <button type="button" disabled={requestBusy} onClick={resetChat} className="rounded-full bg-[#C2410C] px-5 py-2.5 text-sm font-semibold text-white hover:bg-[#9A3412] focus-visible:outline-2 focus-visible:outline-[#C2410C] disabled:opacity-50">Start new chat</button>
          </div>
        </div>
      </dialog>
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
            <button type="button" onClick={handleNewChat} disabled={requestBusy || !sessionId} className="rounded-md border border-border-warm bg-canvas px-3 py-1.5 text-xs font-semibold text-terracotta disabled:opacity-50">+ New Chat</button>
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
            <button type="button" onClick={handleNewChat}
              disabled={requestBusy || !sessionId}
              className="ml-auto shrink-0 rounded-lg border border-blue-300 bg-white px-3 py-1.5 font-semibold disabled:opacity-50">
              Start New Chat
            </button>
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

            const thinkingAboveThis =
              showAgentThinking && msg.id === streamingAssistantId;

            return (
              <Fragment key={msg.id}>
                {thinkingAboveThis && (
                  <AgentThinkingBubble
                    steps={agentSteps}
                    startedAt={agentTurnStartedAt}
                    voicePhase={voiceActivityPhase}
                  />
                )}
              <div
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
              </Fragment>
            );
          })}

          {showAgentThinking && !streamingAssistantId && (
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
        {!handoffActive && quickReplies.length > 0 && (
          <div className="flex flex-wrap gap-2 px-5 pb-3">
            {quickReplies.map((chip) => (
              <button
                key={chip}
                type="button"
                disabled={requestBusy}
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
          {!handoffActive && !newChatOpen && <VoiceButtonSlot
            key={sessionId}
            sessionId={sessionId}
            lastReplyText={lastReplyText}
            lastReplySeq={lastReplySeq}
            sttLang={voiceInputLang}
            ttsLang={voiceOutputLang}
            disabled={requestBusy || !sessionId}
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
          />}

          <input
            type="text"
            value={input}
            onChange={(e) => setInput(e.target.value)}
            disabled={handoffActive || requestBusy || !sessionId}
            placeholder="Type in English, Roman Urdu or اردو..."
            dir="auto"
            style={{ unicodeBidi: "plaintext" }}
            className="h-10 min-w-0 flex-1 rounded-md border border-border-warm bg-canvas px-4 text-sm text-ink placeholder:text-ink-faint focus:border-terracotta focus:bg-surface focus:outline-none [text-align:start]"
          />

          <button
            type="submit"
            disabled={requestBusy || handoffActive || !sessionId || !input.trim()}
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
              aria-disabled={handoffActive || requestBusy || cart.items.length === 0}
              onClick={(e) => { if (handoffActive || requestBusy || cart.items.length === 0) e.preventDefault(); }}
              className={`block flex-1 rounded-md py-3 text-center text-xs font-bold transition-colors ${
                handoffActive || requestBusy || cart.items.length === 0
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

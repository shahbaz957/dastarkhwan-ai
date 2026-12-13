"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import { useCustomer } from "@/context/CustomerContext";
import { ChatMessageBody } from "@/components/ChatMessageBody";
import { VoiceButtonSlot } from "./VoiceButtonSlot";

const QUICK_PROMPTS = [
  "karahi chahiye",
  "Deal 2 with Pepsi instead of 7up, kam mirch",
  "ek chicken karahi half aur 2 naan",
  "Kal 7 baje pickup ke liye Deal 2",
  "Mujhe human staff se baat karni hai",
];

export function ChatPanel() {
  const router = useRouter();
  const {
    sessionId,
    messages,
    chatLoading,
    chatError,
    lastReplyText,
    needsConfirmation,
    handoffActive,
    handoffReason,
    etaMinutes,
    scheduledFor,
    cart,
    sendChatMessage,
    confirmCurrentOrder,
    confirmLoading,
    confirmError,
    setCartOpen,
    trackedOrders,
    submitOrderFeedback,
  } = useCustomer();

  const [input, setInput] = useState("");
  const endRef = useRef<HTMLDivElement | null>(null);

  const streamingAssistantId = useMemo(() => {
    if (!chatLoading || messages.length === 0) return null;
    const last = messages[messages.length - 1];
    return last?.role === "assistant" ? last.id : null;
  }, [chatLoading, messages]);

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, chatLoading]);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!input.trim() || chatLoading) return;
    const text = input;
    setInput("");
    await sendChatMessage(text, "text");
  };

  const handleConfirm = async () => {
    const res = await confirmCurrentOrder();
    if (res?.order_id) {
      router.push("/orders");
    }
  };

  return (
    <section className="flex h-160 flex-col rounded-md border border-border-warm bg-surface shadow-xs">
      {/* Header */}
      <div className="flex items-center justify-between border-b border-border-warm px-4 py-3">
        <div>
          <h2 className="text-base font-bold text-ink">
            Order Assistant (Urdu / English)
          </h2>
          <p className="text-xs text-ink-muted">
            Type or speak naturally — e.g. &ldquo;do chicken biryani, ek
            spicy&rdquo;
          </p>
        </div>
        {etaMinutes !== null && (
          <span
            className={`rounded-md px-2.5 py-1 text-xs font-semibold ${
              etaMinutes >= 35
                ? "bg-warn-soft text-warn-text"
                : "bg-success-soft text-emerald-brand"
            }`}
          >
            ETA ~{etaMinutes} min{etaMinutes >= 35 ? " (Busy)" : ""}
          </span>
        )}
      </div>

      {/* Staff Handoff Banner (Module 9) */}
      {handoffActive && (
        <div className="border-b border-blue-200 bg-blue-50 px-4 py-2.5 text-xs text-blue-900">
          <span className="font-semibold">Staff Handoff Active:</span> Your
          conversation and cart have been forwarded to our team
          {handoffReason ? ` (${handoffReason.replaceAll("_", " ")})` : ""}.
        </div>
      )}

      {/* Messages Area */}
      <div className="flex-1 space-y-3 overflow-y-auto p-4">
        {messages.length === 0 && (
          <div className="space-y-3 py-4 text-center">
            <p className="text-sm font-medium text-ink-muted">
              Assalam-o-Alaikum! Kya order karna chahenge?
            </p>
            <div className="flex flex-wrap justify-center gap-1.5">
              {QUICK_PROMPTS.map((prompt) => (
                <button
                  key={prompt}
                  type="button"
                  disabled={chatLoading}
                  onClick={() => sendChatMessage(prompt, "text")}
                  className="rounded-md border border-border-warm bg-canvas px-3 py-1.5 text-xs text-ink-muted hover:hover:border-terracotta hover:bg-brand-soft hover:text-warn-text"
                >
                  {prompt}
                </button>
              ))}
            </div>
          </div>
        )}

        {messages.map((msg) => {
          const isUser = msg.role === "user";
          const isSystem = msg.role === "system";

          if (isSystem) {
            return (
              <div
                key={msg.id}
                className="mx-auto max-w-md rounded-md border border-emerald-brand/30 bg-success-soft px-3.5 py-2 text-center text-xs font-medium text-emerald-brand"
              >
                {msg.text}
              </div>
            );
          }

          return (
            <div
              key={msg.id}
              className={`flex ${isUser ? "justify-end" : "justify-start"}`}
            >
              <div
                className={`max-w-[85%] rounded-md px-3.5 py-2.5 text-sm leading-relaxed ${
                  isUser
                    ? "bg-terracotta text-white"
                    : msg.handoff
                    ? "border border-blue-200 bg-blue-50 text-blue-950"
                    : "border border-border-warm bg-canvas text-ink"
                }`}
              >
                {isUser && (msg.channel === "voice" || msg.interrupted) && (
                  <div className="mb-1 flex items-center gap-1.5 text-[10px] font-semibold uppercase opacity-90">
                    {msg.channel === "voice" && <span>Voice</span>}
                    {msg.interrupted && (
                      <span className="rounded bg-surface/20 px-1.5 py-0.5">
                        Barge-in
                      </span>
                    )}
                  </div>
                )}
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
                {!isUser && msg.scheduled_for && (
                  <p className="mt-1.5 rounded-md bg-warn-soft/80 px-2 py-1 text-xs font-medium text-warn-text">
                    Scheduled Pickup:{" "}
                    {new Date(msg.scheduled_for).toLocaleString()}
                  </p>
                )}
              </div>
            </div>
          );
        })}

        {chatLoading && (
          <div className="flex justify-start">
            <div className="rounded-md border border-border-warm bg-canvas px-4 py-2.5 text-xs text-ink-muted">
              Dastarkhwan AI is checking menu &amp; cart...
            </div>
          </div>
        )}
        <div ref={endRef} />
      </div>

      {/* Error Bar */}
      {(chatError || confirmError) && (
        <div className="border-t border-danger-border bg-danger-soft px-4 py-2 text-xs font-medium text-danger">
          {chatError || confirmError}
        </div>
      )}

      {/* Confirmation Callout (strictly driven by needs_confirmation) */}
      {needsConfirmation && cart.items.length > 0 && (
        <div className="border-t border-emerald-brand/30 bg-success-soft px-4 py-3">
          <div className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
            <div className="text-xs text-emerald-brand">
              <p className="font-bold">
                Ready to confirm • Total Rs {cart.total.toLocaleString()}
              </p>
              <p className="text-emerald-brand">
                {scheduledFor
                  ? `Pickup: ${new Date(scheduledFor).toLocaleString()}`
                  : etaMinutes
                  ? `Estimated prep time: ~${etaMinutes} mins`
                  : "Review your cart or confirm now"}
              </p>
            </div>
            <div className="flex items-center gap-2">
              <button
                type="button"
                onClick={() => setCartOpen(true)}
                className="rounded-md border border-emerald-brand/40 bg-surface px-3 py-2 text-xs font-semibold text-emerald-brand hover:bg-success-soft"
              >
                Review Cart
              </button>
              <button
                type="button"
                disabled={confirmLoading}
                onClick={handleConfirm}
                className="rounded-md bg-terracotta px-4 py-2 text-xs font-bold text-white shadow-xs hover:bg-terracotta-dark disabled:opacity-50"
              >
                {confirmLoading ? "Confirming..." : "Confirm Order"}
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Input + Voice Slot */}
      <form
        onSubmit={handleSubmit}
        className="flex items-center gap-2 border-t border-border-warm p-3"
      >
        <VoiceButtonSlot
          sessionId={sessionId}
          lastReplyText={lastReplyText}
          playReplyTts={false}
          disabled={chatLoading}
          onTranscript={async (text, opts) => {
            return sendChatMessage(text, "voice", opts);
          }}
          onVoiceRating={async (rating, tags = []) => {
            const latestOrder = trackedOrders[0];
            if (latestOrder) {
              await submitOrderFeedback(latestOrder.order_id, rating, tags);
            }
          }}
        />

        <input
          type="text"
          value={input}
          onChange={(e) => setInput(e.target.value)}
          disabled={chatLoading}
          placeholder="Type your order in Urdu or English..."
          dir="auto"
          style={{ unicodeBidi: "plaintext" }}
          className="h-10 flex-1 rounded-md border border-border-warm px-3.5 text-sm text-ink [text-align:start] focus:border-terracotta focus:outline-none disabled:bg-canvas"
        />

        <button
          type="submit"
          disabled={chatLoading || !input.trim()}
          className="h-10 rounded-md bg-terracotta px-4 text-sm font-semibold text-white hover:bg-terracotta-dark disabled:opacity-50"
        >
          Send
        </button>
      </form>
    </section>
  );
}

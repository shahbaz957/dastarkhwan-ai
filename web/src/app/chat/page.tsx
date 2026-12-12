"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import Link from "next/link";
import * as api from "@/lib/api";
import { useCustomer } from "@/context/CustomerContext";
import { VoiceButtonSlot } from "@/components/VoiceButtonSlot";

export default function ChatPage() {
  const {
    sessionId,
    messages,
    chatLoading,
    chatError,
    lastReplyText,
    sendChatMessage,
    handoffActive,
    handoffReason,
    needsConfirmation,
    etaMinutes,
    cart,
    trackedOrders,
    updateTrackedOrder,
  } = useCustomer();

  const [input, setInput] = useState("");
  const [speaking, setSpeaking] = useState(false);
  const [voiceRatingNotice, setVoiceRatingNotice] = useState<string | null>(
    null
  );
  const [previewFailed, setPreviewFailed] = useState(false);
  const bottomRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, chatLoading]);

  useEffect(() => {
    if (!lastReplyText) return;
    const lastUser = [...messages].reverse().find((m) => m.role === "user");
    if (lastUser?.channel !== "voice") return;

    setSpeaking(true);
    const timer = setTimeout(() => setSpeaking(false), 2500);
    return () => clearTimeout(timer);
  }, [lastReplyText, messages]);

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

  const stateDot = chatLoading
    ? "bg-[#D97706] animate-pulse"
    : speaking
    ? "bg-[#C2410C] animate-pulse"
    : "bg-[#0F5132]";

  const stateLabel = chatLoading
    ? "Thinking..."
    : speaking
    ? "Speaking..."
    : "Ready";

  return (
    <div className="mx-auto grid max-w-6xl grid-cols-1 gap-6 lg:grid-cols-12">
      {/* Main Chat Panel */}
      <div className="flex h-[74vh] flex-col overflow-hidden rounded-3xl border border-[#EAE2D6] bg-white shadow-sm sm:h-[78vh] lg:col-span-8">
        {/* Header */}
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[#EAE2D6] px-5 py-4">
          <div className="flex items-center gap-3">
            <div className="flex h-10 w-10 items-center justify-center rounded-2xl bg-[#FAF2EA] text-[#C2410C]">
              <svg
                className="h-5 w-5"
                fill="none"
                viewBox="0 0 24 24"
                stroke="currentColor"
                strokeWidth={1.8}
              >
                <path
                  strokeLinecap="round"
                  strokeLinejoin="round"
                  d="M8 10h.01M12 10h.01M16 10h.01M9 16H5a2 2 0 01-2-2V6a2 2 0 012-2h14a2 2 0 012 2v8a2 2 0 01-2 2h-4l-4 4v-4z"
                />
              </svg>
            </div>
            <div>
              <h1 className="text-sm font-bold text-[#1C1917] sm:text-base">
                Dastarkhwan AI
              </h1>
              <p className="text-xs text-[#6B6258]">
                Your table-side ordering companion (English, Roman Urdu &amp;
                اردو)
              </p>
            </div>
          </div>

          <div className="flex items-center gap-2">
            <span className="inline-flex items-center gap-1.5 rounded-full border border-[#EAE2D6] bg-[#FAF7F2] px-3 py-1 text-xs font-semibold text-[#1C1917]">
              <span className={`h-2 w-2 rounded-full ${stateDot}`} />
              {stateLabel}
            </span>
            {etaMinutes && (
              <span className="rounded-full bg-[#0F5132] px-3.5 py-1 text-xs font-semibold text-white">
                ETA ~{etaMinutes} min
              </span>
            )}
          </div>
        </div>

        {/* Staff Handoff Banner */}
        {handoffActive && (
          <div className="flex items-center gap-2 border-b border-[#D6E6F5] bg-[#EAF3FB] px-5 py-2.5 text-xs font-medium text-[#1E4E79]">
            <span className="font-bold">↗ Staff Handoff Active:</span>
            <span>
              {handoffReason ||
                "Staff ko bhej diya hai — connected with your full cart & chat."}
            </span>
          </div>
        )}

        {/* Voice Feedback Confirmation */}
        {voiceRatingNotice && (
          <div className="border-b border-[#CDE6D6] bg-[#EDF7F0] px-5 py-2 text-xs font-semibold text-[#0F5132]">
            {voiceRatingNotice}
          </div>
        )}

        {/* Message List */}
        <div className="flex-1 space-y-3.5 overflow-y-auto p-5">
          {messages.length === 0 && (
            <div className="max-w-lg rounded-2xl bg-[#F6F2EB] px-4 py-3.5 text-sm text-[#1C1917]">
              <p className="font-medium">
                Assalam-o-alaikum! What sounds good today?
              </p>
              <p className="mt-1 text-xs text-[#6B6258]">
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
                  className="rounded-2xl border border-[#CDE6D6] bg-[#EDF7F0] px-4 py-2 text-center text-xs font-semibold text-[#0F5132]"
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
                  className={`max-w-[85%] rounded-2xl px-4 py-3 text-sm leading-relaxed ${
                    isUser
                      ? "bg-[#C2410C] text-white"
                      : "bg-[#F6F2EB] text-[#1C1917]"
                  }`}
                >
                  <p>{msg.text}</p>

                  {isUser && (msg.channel === "voice" || msg.interrupted) && (
                    <span className="mt-2 inline-flex items-center gap-1 rounded-full bg-black/20 px-2.5 py-0.5 text-[10px] font-semibold tracking-wide uppercase text-white/95">
                      {msg.channel === "voice" ? "VOICE" : "TEXT"}
                      {msg.interrupted ? " · BARGE-IN" : ""}
                    </span>
                  )}
                </div>
              </div>
            );
          })}

          {chatLoading && (
            <div className="inline-block rounded-2xl bg-[#F6F2EB] px-4 py-2.5 text-xs font-medium text-[#6B6258]">
              Thinking...
            </div>
          )}

          {chatError && (
            <div className="rounded-2xl border border-red-200 bg-red-50 px-4 py-2.5 text-xs font-semibold text-red-700">
              {chatError}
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
                className="rounded-full border border-[#EAE2D6] bg-white px-3.5 py-1.5 text-xs font-semibold text-[#C2410C] transition-colors hover:border-[#C2410C] hover:bg-[#FAF2EA] disabled:opacity-50"
              >
                {chip}
              </button>
            ))}
          </div>
        )}

        {/* Composer */}
        <form
          onSubmit={handleSend}
          className="flex flex-wrap items-center gap-2 border-t border-[#EAE2D6] bg-white p-3.5 sm:flex-nowrap"
        >
          <VoiceButtonSlot
            sessionId={sessionId}
            lastReplyText={lastReplyText}
            disabled={chatLoading}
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
            className="h-10 min-w-0 flex-1 rounded-full border border-[#EAE2D6] bg-[#FAF7F2] px-4 text-sm text-[#1C1917] placeholder:text-[#8C8277] focus:border-[#C2410C] focus:bg-white focus:outline-none"
          />

          <button
            type="submit"
            disabled={chatLoading || !input.trim()}
            className="h-10 rounded-full bg-[#1C1917] px-5 text-xs font-semibold text-white transition-colors hover:bg-[#332E2A] disabled:opacity-45"
          >
            Send
          </button>
        </form>
      </div>

      {/* Right Sticky Live Cart Card */}
      <aside className="flex h-fit flex-col justify-between rounded-3xl border border-[#EAE2D6] bg-white p-6 shadow-sm lg:col-span-4">
        <div className="space-y-4">
          <div className="flex items-start justify-between">
            <div>
              <p className="text-[11px] font-bold tracking-wider uppercase text-[#C2410C]">
                Live Cart
              </p>
              <h2 className="mt-0.5 font-serif text-2xl font-bold text-[#1C1917]">
                Your order
              </h2>
            </div>
            <span className="rounded-full bg-[#F6F2EB] px-3 py-1 text-xs font-semibold text-[#6B6258]">
              {totalQty} {totalQty === 1 ? "item" : "items"}
            </span>
          </div>

          {!previewFailed && (
            <div className="overflow-hidden rounded-2xl border border-[#EAE2D6] bg-[#F6F2EB]">
              <img
                src="/images/karahi.jpg"
                alt="Dastarkhwan signature dish"
                onError={() => setPreviewFailed(true)}
                className="h-36 w-full object-cover"
              />
            </div>
          )}

          {cart.items.length === 0 ? (
            <p className="rounded-2xl bg-[#FAF7F2] p-4 text-xs leading-relaxed text-[#6B6258]">
              Your cart is empty. Speak or type what you&apos;re craving and
              your items will appear here live.
            </p>
          ) : (
            <ul className="divide-y divide-[#EAE2D6]">
              {cart.items.map((item, idx) => (
                <li
                  key={`${item.item_id || item.name}_${idx}`}
                  className="flex items-start justify-between gap-2 py-3 text-sm"
                >
                  <div>
                    <p className="font-semibold text-[#1C1917]">
                      {item.qty} &times; {item.name}
                    </p>
                    {item.person_label && (
                      <p className="mt-0.5 text-xs text-[#6B6258]">
                        {item.person_label}
                      </p>
                    )}
                    {Object.keys(item.modifiers || {}).length > 0 && (
                      <p className="mt-0.5 text-xs text-[#6B6258]">
                        {Object.values(item.modifiers).join(" · ")}
                      </p>
                    )}
                  </div>
                  <span className="shrink-0 font-semibold tabular-nums text-[#1C1917]">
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

        <div className="mt-5 space-y-3 border-t border-[#EAE2D6] pt-4">
          <div className="flex items-baseline justify-between">
            <span className="text-sm text-[#6B6258]">Estimated total</span>
            <span className="text-xl font-bold tabular-nums text-[#1C1917]">
              Rs {cart.total.toLocaleString()}
            </span>
          </div>

          {etaMinutes && (
            <span className="inline-flex items-center gap-1.5 rounded-full bg-[#EDF7F0] px-3 py-1 text-xs font-semibold text-[#0F5132]">
              <span className="h-2 w-2 rounded-full bg-[#0F5132]" />
              Ready in ~{etaMinutes} minutes
            </span>
          )}

          <div className="flex items-center gap-2 pt-1">
            <Link
              href="/checkout"
              className={`block flex-1 rounded-full py-3 text-center text-xs font-bold transition-colors ${
                cart.items.length === 0
                  ? "pointer-events-none bg-[#EAE2D6] text-[#8C8277]"
                  : "bg-[#C2410C] text-white hover:bg-[#9A3412]"
              }`}
            >
              Confirm order &rarr;
            </Link>
            <Link
              href="/cart"
              className="rounded-full border border-[#EAE2D6] px-4 py-3 text-xs font-semibold text-[#1C1917] hover:bg-[#FAF7F2]"
            >
              Edit
            </Link>
          </div>

          <p className="text-center text-[11px] text-[#8C8277]">
            Pickup or dine-in · pay at the restaurant
          </p>
        </div>
      </aside>
    </div>
  );
}
"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import Link from "next/link";
import { useCustomer } from "@/context/CustomerContext";

export default function ChatPage() {
  const {
    messages,
    chatLoading,
    chatError,
    sendChatMessage,
    handoffActive,
    handoffReason,
    needsConfirmation,
    etaMinutes,
    cart,
  } = useCustomer();

  const [input, setInput] = useState("");
  const [bargeInMode, setBargeInMode] = useState(false);
  const bottomRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, chatLoading]);

  // Tappable clarification / substitution chips based on latest assistant message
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
      chips.push("Chicken Tikka instead", "Malai Boti instead", "Skip that item");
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
    await sendChatMessage(text, "text", { interrupted: bargeInMode });
    setBargeInMode(false);
  };

  return (
    <div className="mx-auto grid max-w-5xl grid-cols-1 gap-5 lg:grid-cols-3">
      {/* Main Chat Column */}
      <div className="flex h-[78vh] flex-col rounded-2xl border border-zinc-200 bg-white shadow-xs lg:col-span-2">
        {/* Top Bar */}
        <div className="flex items-center justify-between border-b border-zinc-200 px-5 py-3.5">
          <div>
            <h1 className="text-base font-bold text-zinc-900">
              Order Assistant (Urdu / English)
            </h1>
            <p className="text-xs text-zinc-500">
              Type or speak naturally &mdash; e.g. &ldquo;do chicken biryani, ek spicy&rdquo;
            </p>
          </div>
          {etaMinutes && (
            <span className="rounded-full bg-emerald-100 px-3 py-1 text-xs font-bold text-emerald-800">
              ETA ~{etaMinutes} min
            </span>
          )}
        </div>

        {/* Staff Handoff Banner (chat stays usable) */}
        {handoffActive && (
          <div className="border-b border-blue-200 bg-blue-50 px-5 py-2.5 text-xs text-blue-900">
            <span className="font-bold">Staff ko bhej diya hai:</span>{" "}
            {handoffReason ||
              "Connected to human staff with your full cart and conversation."}
          </div>
        )}

        {/* Messages */}
        <div className="flex-1 space-y-3 overflow-y-auto p-5">
          {messages.length === 0 && (
            <div className="rounded-2xl border border-dashed border-zinc-300 bg-zinc-50 p-6 text-center text-xs text-zinc-600">
              Start ordering in Urdu, Roman Urdu, or English — or tap a suggestion below.
            </div>
          )}

          {messages.map((msg) => {
            const isUser = msg.role === "user";
            const isSystem = msg.role === "system";

            if (isSystem) {
              return (
                <div
                  key={msg.id}
                  className="rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-2 text-center text-xs font-semibold text-emerald-900"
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
                  className={`max-w-[82%] rounded-2xl px-4 py-2.5 text-sm ${
                    isUser
                      ? "bg-amber-600 text-white"
                      : "border border-zinc-200 bg-zinc-50 text-zinc-900"
                  }`}
                >
                  {msg.text}
                </div>
                {isUser && (msg.channel === "voice" || msg.interrupted) && (
                  <span className="mt-1 text-[10px] font-semibold text-zinc-400">
                    {msg.channel === "voice" ? "Voice" : "Text"}
                    {msg.interrupted ? " • Barge-in" : ""}
                  </span>
                )}
              </div>
            );
          })}

          {chatLoading && (
            <div className="inline-block rounded-2xl border border-zinc-200 bg-zinc-50 px-4 py-2 text-xs font-semibold text-zinc-500">
              Thinking...
            </div>
          )}

          {chatError && (
            <div className="rounded-xl bg-red-50 px-4 py-2.5 text-xs font-semibold text-red-700">
              {chatError}
            </div>
          )}

          <div ref={bottomRef} />
        </div>

        {/* Tappable Clarification / Substitution Chips */}
        {quickReplies.length > 0 && (
          <div className="flex flex-wrap gap-1.5 border-t border-zinc-100 bg-zinc-50 px-4 py-2.5">
            {quickReplies.map((chip) => (
              <button
                key={chip}
                type="button"
                disabled={chatLoading}
                onClick={() => sendChatMessage(chip, "text")}
                className="rounded-full border border-amber-300 bg-white px-3 py-1 text-xs font-semibold text-amber-900 hover:bg-amber-50 disabled:opacity-50"
              >
                {chip}
              </button>
            ))}
          </div>
        )}

        {/* Composer */}
        <form
          onSubmit={handleSend}
          className="flex flex-wrap items-center gap-2 border-t border-zinc-200 p-3.5"
        >
          <button
            type="button"
            onClick={() => setBargeInMode((b) => !b)}
            className={`rounded-xl border px-3 py-2 text-xs font-semibold ${
              bargeInMode
                ? "border-red-500 bg-red-50 text-red-700"
                : "border-zinc-300 text-zinc-700 hover:bg-zinc-50"
            }`}
            title="Mark next message as an interruption / correction"
          >
            {bargeInMode ? "Barge-in ON" : "Barge-in"}
          </button>

          <input
            type="text"
            value={input}
            onChange={(e) => setInput(e.target.value)}
            placeholder="Type your order in Urdu or English..."
            className="min-w-[180px] flex-1 rounded-xl border border-zinc-300 px-3.5 py-2 text-sm text-zinc-900"
          />

          <button
            type="submit"
            disabled={chatLoading || !input.trim()}
            className="rounded-xl bg-amber-600 px-4 py-2 text-sm font-bold text-white hover:bg-amber-700 disabled:opacity-50"
          >
            Send
          </button>
        </form>
      </div>

      {/* Side Live Cart Summary */}
      <aside className="flex flex-col justify-between rounded-2xl border border-zinc-200 bg-white p-5 shadow-xs">
        <div className="space-y-3">
          <div className="flex items-center justify-between">
            <h2 className="text-base font-bold text-zinc-900">Live Cart</h2>
            <Link
              href="/cart"
              className="text-xs font-semibold text-amber-700 hover:underline"
            >
              Full Cart &rarr;
            </Link>
          </div>

          {cart.items.length === 0 ? (
            <p className="rounded-xl bg-zinc-50 p-4 text-xs text-zinc-500">
              Your cart is empty. Tell the assistant what you&apos;d like to eat!
            </p>
          ) : (
            <ul className="space-y-2">
              {cart.items.map((item, idx) => (
                <li
                  key={`${item.item_id || item.name}_${idx}`}
                  className="flex items-start justify-between rounded-xl border border-zinc-100 bg-zinc-50 p-2.5 text-xs"
                >
                  <div>
                    <p className="font-bold text-zinc-900">
                      {item.qty} &times; {item.name}
                    </p>
                    {item.person_label && (
                      <span className="text-[11px] font-semibold text-amber-800">
                        For: {item.person_label}
                      </span>
                    )}
                  </div>
                  <span className="font-bold text-zinc-800">
                    Rs {(item.line_total ?? item.unit_price * item.qty).toLocaleString()}
                  </span>
                </li>
              ))}
            </ul>
          )}
        </div>

        <div className="mt-4 space-y-3 border-t border-zinc-200 pt-4">
          <div className="flex justify-between text-sm font-extrabold text-zinc-900">
            <span>Total (incl. tax)</span>
            <span>Rs {cart.total.toLocaleString()}</span>
          </div>

          <Link
            href="/checkout"
            className={`block w-full rounded-xl py-3 text-center text-xs font-extrabold ${
              cart.items.length === 0
                ? "pointer-events-none bg-zinc-200 text-zinc-500"
                : needsConfirmation
                ? "bg-emerald-600 text-white hover:bg-emerald-700"
                : "bg-zinc-900 text-white hover:bg-zinc-800"
            }`}
          >
            {needsConfirmation
              ? "Review & Confirm Order →"
              : "Go to Checkout →"}
          </Link>
        </div>
      </aside>
    </div>
  );
}
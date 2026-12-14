"use client";

import { useCallback, useEffect, useState } from "react";
import { getHandoffs, handleHandoff } from "@/lib/admin-api";
import {
  EmptyState,
  ErrorState,
  getStatusTone,
  LoadingState,
  PageHeader,
  StatusBadge,
} from "../_components/AdminUI";

type HandoffCase = Awaited<ReturnType<typeof getHandoffs>>[number] & {
  handoff_id?: string;
  status?: string;
  transcript?: string[];
  summary?: string;
  staff_reply?: string;
};

export default function HandoffsPage() {
  const [cases, setCases] = useState<HandoffCase[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [busyId, setBusyId] = useState<string | null>(null);
  const [replyDrafts, setReplyDrafts] = useState<Record<string, string>>({});
  const [editingId, setEditingId] = useState<string | null>(null);
  const [editCartItems, setEditCartItems] = useState<
    { item_id: string; name: string; qty: number; line_total: number; unit_price: number }[]
  >([]);

  const load = useCallback(async () => {
    setError(null);
    try {
      const res = await getHandoffs();
      setCases(
        res.map((c, idx) => ({
          ...c,
          handoff_id: (c as HandoffCase).handoff_id || `ho_${301 + idx}`,
          status: (c as HandoffCase).status || "pending",
        }))
      );
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load handoffs");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  function openModifyEditor(c: HandoffCase, id: string) {
    setEditingId(id);
    setEditCartItems(
      (c.cart?.items || []).map((item) => {
        const qty = Math.max(1, Number(item.qty || 1));
        const lineTotal = Number(item.line_total || 0);
        return {
          item_id: item.item_id,
          name: item.name,
          qty,
          line_total: lineTotal,
          unit_price: Math.round(lineTotal / qty) || 0,
        };
      })
    );
  }

  function updateEditQty(idx: number, nextQty: number) {
    setEditCartItems((prev) =>
      prev.map((item, i) => {
        if (i !== idx) return item;
        const qty = Math.max(0, nextQty);
        return { ...item, qty, line_total: qty * item.unit_price };
      })
    );
  }

  async function onAction(
    handoffId: string,
    action: "approve" | "reject" | "modify",
    customCart?: { items: typeof editCartItems; total: number }
  ) {
    setBusyId(handoffId);
    try {
      const replyText = (replyDrafts[handoffId] || "").trim();
      const res = await handleHandoff(handoffId, {
        action,
        ...(customCart ? { cart: customCart } : {}),
        ...(replyText ? { reply_text: replyText } : {}),
      });
      setCases((prev) =>
        prev.map((c) =>
          c.handoff_id === handoffId
            ? {
                ...c,
                status: res.status,
                staff_reply: res.reply_text,
                ...(customCart
                  ? {
                      cart: {
                        ...c.cart,
                        items: customCart.items as unknown as HandoffCase["cart"]["items"],
                        subtotal: customCart.total,
                        total: customCart.total,
                      },
                    }
                  : {}),
              }
            : c
        )
      );
      if (editingId === handoffId) {
        setEditingId(null);
      }
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Failed to process handoff"
      );
    } finally {
      setBusyId(null);
    }
  }

  if (loading) return <LoadingState label="Loading handoff inbox..." />;
  if (error) return <ErrorState message={error} onRetry={load} />;
  if (cases.length === 0) {
    return (
      <EmptyState
        title="No handoff cases"
        description="When the AI agent needs staff help, cases appear here with full transcript and cart."
      />
    );
  }

  return (
    <div className="space-y-6">
      <PageHeader
        title="Staff Handoff Inbox"
        subtitle="Review transcript and cart so the customer never repeats themselves"
      />

      <div className="space-y-5">
        {cases.map((c) => {
          const id = c.handoff_id || c.session_id;
          return (
            <article key={id} className="admin-card p-6 space-y-4">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <span className="text-xl font-bold text-admin-text">
                    Case #{id}
                  </span>
                  <span className="ml-3 text-base text-admin-text-muted">
                    Session: {c.session_id}
                  </span>
                </div>
                <div className="flex items-center gap-2">
                  <StatusBadge label={c.handoff_reason} tone="warn" />
                  <StatusBadge
                    label={c.status || "pending"}
                    tone={getStatusTone(c.status || "pending")}
                  />
                </div>
              </div>

              <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
                <div className="rounded-md bg-admin-surface-muted p-4 space-y-2">
                  <p className="text-sm font-bold uppercase text-admin-text-muted">
                    Transcript / Context
                  </p>
                  <p className="text-base text-admin-text">
                    {c.summary || c.reply_text}
                  </p>
                  {c.transcript && c.transcript.length > 0 && (
                    <ul className="space-y-1 text-sm text-admin-text-muted pt-2 border-t border-admin-border">
                      {c.transcript.map((line, i) => (
                        <li key={i}>{line}</li>
                      ))}
                    </ul>
                  )}
                </div>

                <div className="rounded-md border border-admin-border p-4 space-y-2">
                  <p className="text-sm font-bold uppercase text-admin-text-muted">
                    Customer Cart
                  </p>
                  <ul className="space-y-1.5 text-base">
                    {c.cart.items.map((item, i) => (
                      <li
                        key={`${item.item_id}-${i}`}
                        className="flex justify-between font-medium"
                      >
                        <span>
                          {item.qty}× {item.name}
                        </span>
                        <span>Rs. {item.line_total}</span>
                      </li>
                    ))}
                  </ul>
                  <p className="text-lg font-bold pt-2 border-t border-admin-border flex justify-between">
                    <span>Total</span>
                    <span>Rs. {c.cart.total}</span>
                  </p>
                </div>
              </div>

              {c.staff_reply && (
                <div className="rounded-md border border-admin-success-border bg-admin-success-bg px-4 py-2.5 text-base font-semibold text-admin-success-text">
                  Customer resumed: &ldquo;{c.staff_reply}&rdquo;
                </div>
              )}

              {(c.status || "pending") === "pending" && (
                <div className="space-y-3 pt-2">
                  {editingId === id && (
                    <div className="rounded-md border border-admin-border bg-admin-surface-muted p-4 space-y-3">
                      <p className="text-sm font-bold uppercase text-admin-text-muted">
                        Modify Customer Cart
                      </p>
                      {editCartItems.length === 0 ? (
                        <p className="text-sm text-admin-text-muted">
                          No items in cart. Add a staff reply below to inform the customer.
                        </p>
                      ) : (
                        <div className="space-y-2">
                          {editCartItems.map((item, idx) => (
                            <div
                              key={`${item.item_id}-${idx}`}
                              className="flex flex-wrap items-center justify-between gap-3 rounded border border-admin-border bg-admin-surface px-3 py-2"
                            >
                              <span className="font-semibold text-admin-text">
                                {item.name} (Rs. {item.unit_price} each)
                              </span>
                              <div className="flex items-center gap-2">
                                <button
                                  type="button"
                                  onClick={() => updateEditQty(idx, item.qty - 1)}
                                  className="admin-btn-secondary cursor-pointer px-2.5 py-1 text-sm"
                                >
                                  −
                                </button>
                                <span className="w-8 text-center font-bold">
                                  {item.qty}
                                </span>
                                <button
                                  type="button"
                                  onClick={() => updateEditQty(idx, item.qty + 1)}
                                  className="admin-btn-secondary cursor-pointer px-2.5 py-1 text-sm"
                                >
                                  +
                                </button>
                                <span className="ml-2 font-semibold text-admin-text">
                                  Rs. {item.line_total}
                                </span>
                              </div>
                            </div>
                          ))}
                          <p className="text-right font-bold text-admin-text">
                            New Total: Rs.{" "}
                            {editCartItems.reduce((sum, i) => sum + i.line_total, 0)}
                          </p>
                        </div>
                      )}
                      <div className="flex flex-wrap gap-2">
                        <button
                          type="button"
                          onClick={() => {
                            const filtered = editCartItems.filter((i) => i.qty > 0);
                            const total = filtered.reduce((sum, i) => sum + i.line_total, 0);
                            onAction(id, "modify", { items: filtered, total });
                          }}
                          disabled={busyId === id}
                          className="admin-btn-primary cursor-pointer"
                        >
                          {busyId === id ? "Saving..." : "Save Modification & Resume"}
                        </button>
                        <button
                          type="button"
                          onClick={() => setEditingId(null)}
                          className="admin-btn-secondary cursor-pointer"
                        >
                          Cancel
                        </button>
                      </div>
                    </div>
                  )}

                  <input
                    type="text"
                    value={replyDrafts[id] || ""}
                    onChange={(e) =>
                      setReplyDrafts((prev) => ({
                        ...prev,
                        [id]: e.target.value,
                      }))
                    }
                    placeholder="Staff reply to customer (e.g. Adjusted quantity & noted spice request)..."
                    className="w-full rounded-md border border-admin-border bg-admin-surface px-3.5 py-2 text-base"
                  />
                  <div className="flex flex-wrap gap-3">
                    <button
                      onClick={() => onAction(id, "approve")}
                      disabled={busyId === id}
                      className="admin-btn-primary cursor-pointer"
                    >
                      Approve &amp; Resume
                    </button>
                    <button
                      onClick={() => openModifyEditor(c, id)}
                      disabled={busyId === id}
                      className="admin-btn-secondary cursor-pointer"
                    >
                      Modify Cart &amp; Reply
                    </button>
                    <button
                      onClick={() => onAction(id, "reject")}
                      disabled={busyId === id}
                      className="admin-btn-secondary cursor-pointer"
                    >
                      Reject
                    </button>
                  </div>
                </div>
              )}
            </article>
          );
        })}
      </div>
    </div>
  );
}

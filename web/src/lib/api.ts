import type {
  Cart,
  ChatRequest,
  ChatResponse,
  FeedbackRequest,
  FeedbackResponse,
  MenuResponse,
  OrderCancelResponse,
  OrderConfirmRequest,
  OrderConfirmResponse,
  OrderStatusResponse,
  ReservationRequest,
  ReservationResponse,
} from "@/types/customer";
import {
  MOCK_CHAT_CLARIFY,
  MOCK_CHAT_DEAL,
  MOCK_CHAT_HANDOFF,
  MOCK_CHAT_ORDER,
  MOCK_FEEDBACK,
  MOCK_MENU,
  MOCK_ORDER_CANCEL,
  MOCK_ORDER_CONFIRM,
  MOCK_ORDER_STATUS,
  MOCK_RESERVATION_CREATE,
} from "./mockFixtures";

export const USE_MOCKS = process.env.NEXT_PUBLIC_USE_MOCKS === "true";
export const API_BASE_URL = (
  process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000"
).replace(/\/$/, "");

const delay = (ms: number) => new Promise((resolve) => setTimeout(resolve, ms));

const MOCK_CANCELLED_STORAGE_KEY = "dastarkhwan_mock_cancelled_orders";
const MOCK_SCHEDULED_STORAGE_KEY = "dastarkhwan_mock_scheduled_orders";

type ScheduledMockInfo = { scheduled_for: string; pickup_code: string };

// In-memory fallbacks (synced with localStorage so mock state survives browser refresh)
const mockCancelledOrders = new Set<string>();
const mockScheduledOrders = new Map<string, ScheduledMockInfo>();
let lastMockCart: Cart | null = null;

function readCancelledSet(): Set<string> {
  if (typeof window === "undefined") return new Set(mockCancelledOrders);
  try {
    const raw = window.localStorage.getItem(MOCK_CANCELLED_STORAGE_KEY);
    const parsed = raw ? (JSON.parse(raw) as string[]) : [];
    return new Set([...mockCancelledOrders, ...parsed]);
  } catch {
    return new Set(mockCancelledOrders);
  }
}

function markOrderCancelled(orderId: string): void {
  const next = readCancelledSet();
  next.add(orderId);
  mockCancelledOrders.add(orderId);
  if (typeof window !== "undefined") {
    try {
      window.localStorage.setItem(
        MOCK_CANCELLED_STORAGE_KEY,
        JSON.stringify(Array.from(next))
      );
    } catch {
      // ignore storage quota/privacy errors
    }
  }
}

function unmarkOrderCancelled(orderId: string): void {
  const next = readCancelledSet();
  next.delete(orderId);
  mockCancelledOrders.delete(orderId);
  if (typeof window !== "undefined") {
    try {
      window.localStorage.setItem(
        MOCK_CANCELLED_STORAGE_KEY,
        JSON.stringify(Array.from(next))
      );
    } catch {
      // ignore storage errors
    }
  }
}

function readScheduledMap(): Record<string, ScheduledMockInfo> {
  const merged: Record<string, ScheduledMockInfo> = Object.fromEntries(
    mockScheduledOrders.entries()
  );
  if (typeof window === "undefined") return merged;
  try {
    const raw = window.localStorage.getItem(MOCK_SCHEDULED_STORAGE_KEY);
    if (raw) {
      Object.assign(merged, JSON.parse(raw) as Record<string, ScheduledMockInfo>);
    }
  } catch {
    // ignore storage errors
  }
  return merged;
}

function saveScheduledOrder(orderId: string, info: ScheduledMockInfo): void {
  mockScheduledOrders.set(orderId, info);
  const next = { ...readScheduledMap(), [orderId]: info };
  if (typeof window !== "undefined") {
    try {
      window.localStorage.setItem(
        MOCK_SCHEDULED_STORAGE_KEY,
        JSON.stringify(next)
      );
    } catch {
      // ignore storage errors
    }
  }
}

/** FastAPI often returns `detail` as an object or validation array — never pass that to `Error` raw. */
export function formatApiErrorDetail(detail: unknown): string {
  if (detail == null) return "Request failed";
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail)) {
    const parts = detail.map((item) => formatApiErrorDetail(item)).filter(Boolean);
    return parts.length > 0 ? parts.join("; ") : "Request failed";
  }
  if (typeof detail === "object") {
    const o = detail as Record<string, unknown>;
    if (typeof o.msg === "string") return o.msg;
    if (typeof o.error === "string") {
      return typeof o.order_id === "string"
        ? `${o.error} (${o.order_id})`
        : o.error;
    }
    if (typeof o.message === "string") return o.message;
    try {
      return JSON.stringify(detail);
    } catch {
      return "Request failed";
    }
  }
  return String(detail);
}

export function isTrackableOrderId(
  orderId: string | null | undefined
): orderId is string {
  if (!orderId || typeof orderId !== "string") return false;
  const trimmed = orderId.trim();
  return (
    trimmed.length > 0 && trimmed !== "null" && trimmed !== "undefined"
  );
}

function recalcMockCart(cart: Cart): Cart {
  const subtotal = cart.items.reduce(
    (sum, item) => sum + (item.line_total ?? item.unit_price * item.qty),
    0
  );
  const tax = Math.round(subtotal * 0.05);
  return {
    items: cart.items,
    subtotal,
    tax,
    total: subtotal + tax,
  };
}

async function apiFetch<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE_URL}${path}`, {
    ...init,
    headers: {
      "Content-Type": "application/json",
      ...(init?.headers || {}),
    },
    cache: "no-store",
  });

  if (!res.ok) {
    let detail: unknown = `Request failed (${res.status})`;
    try {
      const errBody = (await res.json()) as {
        detail?: unknown;
        error?: unknown;
      };
      detail = errBody.detail ?? errBody.error ?? detail;
    } catch {
      // ignore non-JSON error body
    }
    throw new Error(formatApiErrorDetail(detail));
  }

  return res.json() as Promise<T>;
}

export async function getMenu(): Promise<MenuResponse> {
  if (USE_MOCKS) {
    await delay(180);
    return structuredClone(MOCK_MENU);
  }
  return apiFetch<MenuResponse>("/menu");
}

export async function sendChat(payload: ChatRequest): Promise<ChatResponse> {
  if (USE_MOCKS) {
    await delay(300);
    const msg = payload.message.toLowerCase();

    // 1. Handle Remove / Decrement (-) in mock mode
    if (msg.includes("remove")) {
      const baseCart: Cart = lastMockCart
        ? structuredClone(lastMockCart)
        : { items: [], subtotal: 0, tax: 0, total: 0 };

      const decrementOne = /\bremove\s+1\b/.test(msg);
      let updated = false;

      baseCart.items = baseCart.items.reduce<Cart["items"]>((acc, item) => {
        if (!updated && msg.includes(item.name.toLowerCase())) {
          updated = true;
          if (decrementOne && item.qty > 1) {
            const newQty = item.qty - 1;
            acc.push({
              ...item,
              qty: newQty,
              line_total: item.unit_price * newQty,
            });
          }
          return acc;
        }
        acc.push(item);
        return acc;
      }, []);

      if (!updated) {
        baseCart.items = [];
      }

      const finalCart = recalcMockCart(baseCart);
      lastMockCart = structuredClone(finalCart);

      return {
        session_id: payload.session_id,
        reply_text:
          finalCart.items.length === 0
            ? "Removed from your cart. Your cart is now empty."
            : `Updated your cart. Total is Rs ${finalCart.total.toLocaleString()} including tax.`,
        cart: finalCart,
        needs_confirmation: finalCart.items.length > 0,
        order_id: null,
        order_status: null,
        handoff: false,
        handoff_reason: null,
        clarification_count: 0,
        eta_minutes: finalCart.items.length > 0 ? 25 : null,
        scheduled_for: null,
        recovered_session: false,
      };
    }

    // 2. Handle Increment (+) on an existing item in mock mode
    if (/\badd\s+1\b/.test(msg) && lastMockCart && lastMockCart.items.length > 0) {
      const existingIdx = lastMockCart.items.findIndex((item) =>
        msg.includes(item.name.toLowerCase())
      );
      if (existingIdx !== -1) {
        const nextCart = structuredClone(lastMockCart);
        const target = nextCart.items[existingIdx];
        target.qty += 1;
        target.line_total = target.unit_price * target.qty;

        const finalCart = recalcMockCart(nextCart);
        lastMockCart = structuredClone(finalCart);

        return {
          session_id: payload.session_id,
          reply_text: `Added 1 more ${target.name}. Total is Rs ${finalCart.total.toLocaleString()} including tax.`,
          cart: finalCart,
          needs_confirmation: true,
          order_id: null,
          order_status: null,
          handoff: false,
          handoff_reason: null,
          clarification_count: 0,
          eta_minutes: 25,
          scheduled_for: null,
          recovered_session: false,
        };
      }
    }

    // 3. Handle "Yes, confirm order" without overwriting the current mock cart
    if (
      msg.includes("confirm") &&
      lastMockCart &&
      lastMockCart.items.length > 0
    ) {
      return {
        session_id: payload.session_id,
        reply_text:
          "Great! Click 'Confirm order' in your Live Cart to finish checkout.",
        cart: structuredClone(lastMockCart),
        needs_confirmation: true,
        order_id: null,
        order_status: null,
        handoff: false,
        handoff_reason: null,
        clarification_count: 0,
        eta_minutes: 25,
        scheduled_for: null,
        recovered_session: false,
      };
    }

    let response: ChatResponse;
    if (msg.includes("deal 2") || msg.includes("deal do")) {
      response = structuredClone(MOCK_CHAT_DEAL);
    } else if (
      ["complaint", "help", "insaan", "human"].some((k) => msg.includes(k))
    ) {
      response = structuredClone(MOCK_CHAT_HANDOFF);
    } else if (
      msg.includes("karahi chahiye") &&
      !msg.includes("half") &&
      !msg.includes("full")
    ) {
      response = structuredClone(MOCK_CHAT_CLARIFY);
    } else {
      response = structuredClone(MOCK_CHAT_ORDER);
    }

    // Safely extract person_label (never swallows "from cart" or "for pickup")
    const numberedPerson = payload.message.match(/\b(Person\s+\d+)\b/i);
    const namedPerson = payload.message.match(/\bfor\s+([A-Za-z]+)\b/i);
    const ignoredForWords = new Set(["pickup", "later", "tomorrow", "today"]);
    const label = numberedPerson
      ? numberedPerson[1].trim()
      : namedPerson && !ignoredForWords.has(namedPerson[1].toLowerCase())
      ? namedPerson[1].trim()
      : null;

    if (label && response.cart.items.length > 0) {
      response.cart.items = response.cart.items.map((item, idx) =>
        idx === 0 ? { ...item, person_label: label } : item
      );
    }

    // Reflect advance pickup / scheduled ordering in mock mode (Module 6)
    if (
      msg.includes("kal ") ||
      msg.includes("pickup") ||
      msg.includes("schedule") ||
      msg.includes("later")
    ) {
      if (lastMockCart && lastMockCart.items.length > 0) {
        response.cart = structuredClone(lastMockCart);
      }
      const tomorrow = new Date(Date.now() + 24 * 60 * 60 * 1000);
      tomorrow.setHours(19, 0, 0, 0);
      response.scheduled_for = tomorrow.toISOString();
      response.pickup_code = "4821";
      response.reply_text = `Scheduled pickup saved (Code: 4821). Total is Rs ${response.cart.total.toLocaleString()} including tax. Shall I confirm?`;
    }

    if (response.cart.items.length > 0) {
      lastMockCart = structuredClone(response.cart);
    }

    response.session_id = payload.session_id;
    return response;
  }

  return apiFetch<ChatResponse>("/chat", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function confirmOrder(
  payload: OrderConfirmRequest
): Promise<OrderConfirmResponse> {
  if (USE_MOCKS) {
    await delay(250);
    const res = structuredClone(MOCK_ORDER_CONFIRM);
    if (payload.scheduled_for) {
      res.order_id = "ord_2001";
      res.status = "scheduled";
      res.scheduled_for = payload.scheduled_for;
      res.order_type = "pickup";
      res.pickup_code = "4821";
      saveScheduledOrder(res.order_id, {
        scheduled_for: payload.scheduled_for,
        pickup_code: "4821",
      });
    }
    if (isTrackableOrderId(res.order_id)) {
      unmarkOrderCancelled(res.order_id);
    }
    lastMockCart = null;
    return res;
  }

  const body: Record<string, unknown> = { session_id: payload.session_id };
  if (payload.scheduled_for) body.scheduled_for = payload.scheduled_for;
  if (payload.order_type) body.order_type = payload.order_type;

  const res = await apiFetch<OrderConfirmResponse>("/orders/confirm", {
    method: "POST",
    body: JSON.stringify(body),
  });

  if (!isTrackableOrderId(res.order_id) || res.status === "rejected") {
    const mismatches = res.evaluation?.mismatches ?? [];
    const reason =
      mismatches.length > 0
        ? mismatches.map((m) => m.replaceAll("_", " ")).join(", ")
        : "Add items to your cart and confirm only when the assistant asks.";
    throw new Error(`Order could not be confirmed. ${reason}`);
  }

  return res;
}

export interface BeginOrderEditResponse {
  ok: boolean;
  editing_order_id: string;
  order_id: string;
  order_status?: string;
  cart: Cart;
  needs_confirmation: boolean;
  eta_minutes?: number | null;
}

export async function beginOrderEdit(
  sessionId: string,
  orderId: string
): Promise<BeginOrderEditResponse> {
  if (USE_MOCKS) {
    await delay(150);
    return {
      ok: true,
      editing_order_id: orderId,
      order_id: orderId,
      order_status: "placed",
      cart: lastMockCart ?? { items: [], subtotal: 0, tax: 0, total: 0 },
      needs_confirmation: true,
      eta_minutes: 25,
    };
  }
  return apiFetch<BeginOrderEditResponse>(
    `/orders/${encodeURIComponent(orderId)}/begin-edit`,
    {
      method: "POST",
      body: JSON.stringify({ session_id: sessionId }),
    }
  );
}

export async function getOrderStatus(
  orderId: string,
  sessionId: string
): Promise<OrderStatusResponse> {
  if (USE_MOCKS) {
    await delay(150);
    const res = structuredClone(MOCK_ORDER_STATUS);
    res.order_id = orderId;
    if (readCancelledSet().has(orderId)) {
      res.status = "cancelled";
      res.can_cancel = false;
      res.can_change = false;
      return res;
    }
    const sched = readScheduledMap()[orderId];
    if (sched) {
      res.status = "scheduled";
      res.scheduled_for = sched.scheduled_for;
      res.pickup_code = sched.pickup_code;
      res.order_type = "pickup";
    }
    return res;
  }

  const params = new URLSearchParams({ session_id: sessionId });
  return apiFetch<OrderStatusResponse>(
    `/orders/${encodeURIComponent(orderId)}?${params.toString()}`
  );
}

export async function cancelOrder(
  orderId: string,
  sessionId: string
): Promise<OrderCancelResponse> {
  if (USE_MOCKS) {
    await delay(200);
    markOrderCancelled(orderId);
    return {
      ...MOCK_ORDER_CANCEL,
      order_id: orderId,
    };
  }

  const params = new URLSearchParams({ session_id: sessionId });
  return apiFetch<OrderCancelResponse>(
    `/orders/${encodeURIComponent(orderId)}/cancel?${params.toString()}`,
    { method: "POST" }
  );
}

export async function createReservation(
  payload: ReservationRequest
): Promise<ReservationResponse> {
  if (USE_MOCKS) {
    await delay(250);
    return {
      ...MOCK_RESERVATION_CREATE,
      starts_at: `${payload.date}T${payload.time}:00+05:00`,
      readback: `${payload.date} at ${payload.time}, ${payload.party_size} guests for ${payload.name} (${payload.phone}) — confirmed!`,
    };
  }

  return apiFetch<ReservationResponse>("/reservations", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function submitFeedback(
  payload: FeedbackRequest
): Promise<FeedbackResponse> {
  if (USE_MOCKS) {
    await delay(200);
    return {
      ...MOCK_FEEDBACK,
      order_id: payload.order_id,
      rating: payload.rating,
      tags: payload.tags,
    };
  }

  return apiFetch<FeedbackResponse>("/feedback", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}
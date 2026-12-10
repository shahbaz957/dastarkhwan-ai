import type {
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

// In-memory mock trackers so Day 1 mock mode demonstrates cancellation & scheduled pickups cleanly
const mockCancelledOrders = new Set<string>();
const mockScheduledOrders = new Map<
  string,
  { scheduled_for: string; pickup_code: string }
>();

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
    let detail = `Request failed (${res.status})`;
    try {
      const errBody = await res.json();
      detail = errBody.detail || errBody.error || detail;
    } catch {
      // ignore non-JSON error body
    }
    throw new Error(detail);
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

    // Tag person_label in mock mode when user assigns a person (Module 5)
    const personMatch = payload.message.match(/(?:for|person)\s+([A-Za-z0-9 ]+?)(?:$|,|\.)/i);
    if (personMatch && response.cart.items.length > 0) {
      const label = personMatch[0].toLowerCase().startsWith("person")
        ? personMatch[0].trim()
        : personMatch[1].trim();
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
      const tomorrow = new Date(Date.now() + 24 * 60 * 60 * 1000);
      tomorrow.setHours(19, 0, 0, 0);
      response.scheduled_for = tomorrow.toISOString();
      response.pickup_code = "4821";
      response.reply_text = `${response.reply_text} Scheduled pickup for tomorrow at 7:00 PM (Code: 4821).`;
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
      mockScheduledOrders.set(res.order_id, {
        scheduled_for: payload.scheduled_for,
        pickup_code: "4821",
      });
    }
    mockCancelledOrders.delete(res.order_id);
    return res;
  }

  const body: Record<string, unknown> = { session_id: payload.session_id };
  if (payload.scheduled_for) body.scheduled_for = payload.scheduled_for;
  if (payload.order_type) body.order_type = payload.order_type;

  return apiFetch<OrderConfirmResponse>("/orders/confirm", {
    method: "POST",
    body: JSON.stringify(body),
  });
}

export async function getOrderStatus(
  orderId: string
): Promise<OrderStatusResponse> {
  if (USE_MOCKS) {
    await delay(150);
    const res = structuredClone(MOCK_ORDER_STATUS);
    res.order_id = orderId;
    if (mockCancelledOrders.has(orderId)) {
      res.status = "cancelled";
      res.can_cancel = false;
      res.can_change = false;
      return res;
    }
    const sched = mockScheduledOrders.get(orderId);
    if (sched) {
      res.status = "scheduled";
      res.scheduled_for = sched.scheduled_for;
      res.pickup_code = sched.pickup_code;
      res.order_type = "pickup";
    }
    return res;
  }

  return apiFetch<OrderStatusResponse>(`/orders/${encodeURIComponent(orderId)}`);
}

export async function cancelOrder(
  orderId: string
): Promise<OrderCancelResponse> {
  if (USE_MOCKS) {
    await delay(200);
    mockCancelledOrders.add(orderId);
    return {
      ...MOCK_ORDER_CANCEL,
      order_id: orderId,
    };
  }

  return apiFetch<OrderCancelResponse>(
    `/orders/${encodeURIComponent(orderId)}/cancel`,
    {
      method: "POST",
      body: JSON.stringify({}),
    }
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
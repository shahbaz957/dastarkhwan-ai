import type mockQueue from "../../../contracts/fixtures/admin_queue.json";
import type mockOrderStatus from "../../../contracts/fixtures/order_status.json";
import type mockAdvancePickups from "../../../contracts/fixtures/admin_advance_pickups.json";
import type mockMenu from "../../../contracts/fixtures/menu.json";
import type mockReservations from "../../../contracts/fixtures/admin_reservations.json";
import type mockInventory from "../../../contracts/fixtures/admin_inventory.json";
import type mockInventoryAlerts from "../../../contracts/fixtures/admin_inventory_alerts.json";
import type mockAnalytics from "../../../contracts/fixtures/admin_analytics.json";
import type mockDailySummary from "../../../contracts/fixtures/admin_daily_summary.json";
import type mockFailures from "../../../contracts/fixtures/admin_failures.json";
import type mockOrderPatch from "../../../contracts/fixtures/admin_order_patch.json";
import type mockMenuPatch from "../../../contracts/fixtures/admin_menu_patch.json";
import type mockHandoffPatch from "../../../contracts/fixtures/admin_handoff_patch.json";
import type mockPurchaseOrder from "../../../contracts/fixtures/admin_purchase_order.json";
import type mockAnalyticsQuery from "../../../contracts/fixtures/admin_analytics_query.json";
import type mockChatHandoff from "../../../contracts/fixtures/chat_handoff.json";

const USE_MOCKS = process.env.NEXT_PUBLIC_USE_MOCKS === "true";
const API_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

async function request<T>(path: string, options?: RequestInit): Promise<T> {
  const res = await fetch(`${API_URL}${path}`, {
    cache: "no-store",
    ...options,
    headers: {
      ...(options?.body ? { "Content-Type": "application/json" } : {}),
      ...options?.headers,
    },
  });

  if (!res.ok) {
    throw new Error(`Request failed (${res.status}) for ${path}`);
  }

  return res.json() as Promise<T>;
}

async function loadFixture<T>(name: string): Promise<T> {
  const res = await fetch(`/admin/mock-api/${name}`, { cache: "no-store" });
  if (!res.ok) {
    throw new Error(`Failed to load mock fixture: ${name}`);
  }
  return res.json() as Promise<T>;
}

// --- GET endpoints ---

export async function getKitchenQueue() {
  if (USE_MOCKS) return loadFixture<typeof mockQueue>("admin_queue");
  return request<typeof mockQueue>("/admin/queue");
}

export async function getOrderById(id: string) {
  if (USE_MOCKS) {
    const data = await loadFixture<typeof mockOrderStatus>("order_status");
    return { ...data, order_id: id };
  }
  return request<typeof mockOrderStatus>(`/orders/${id}`);
}

export async function getAdvancePickups() {
  if (USE_MOCKS) {
    return loadFixture<typeof mockAdvancePickups>("admin_advance_pickups");
  }
  return request<typeof mockAdvancePickups>("/admin/advance-pickups");
}

export async function getMenu() {
  if (USE_MOCKS) return loadFixture<typeof mockMenu>("menu");
  return request<typeof mockMenu>("/menu");
}

export async function getReservations() {
  if (USE_MOCKS) {
    return loadFixture<typeof mockReservations>("admin_reservations");
  }
  return request<typeof mockReservations>("/admin/reservations");
}

export async function getInventory() {
  if (USE_MOCKS) return loadFixture<typeof mockInventory>("admin_inventory");
  return request<typeof mockInventory>("/admin/inventory");
}

export async function getInventoryAlerts() {
  if (USE_MOCKS) {
    return loadFixture<typeof mockInventoryAlerts>("admin_inventory_alerts");
  }
  return request<typeof mockInventoryAlerts>("/admin/inventory/alerts");
}

export async function getAnalytics() {
  if (USE_MOCKS) return loadFixture<typeof mockAnalytics>("admin_analytics");
  return request<typeof mockAnalytics>("/admin/analytics");
}

export async function getDailySummary() {
  if (USE_MOCKS) {
    return loadFixture<typeof mockDailySummary>("admin_daily_summary");
  }
  return request<typeof mockDailySummary>("/admin/daily-summary");
}

export async function getFailures() {
  if (USE_MOCKS) return loadFixture<typeof mockFailures>("admin_failures");
  return request<typeof mockFailures>("/admin/failures");
}

export async function getHandoffs() {
  if (USE_MOCKS) {
    const data = await loadFixture<typeof mockChatHandoff>("chat_handoff");
    return [data];
  }
  return request<(typeof mockChatHandoff)[]>("/admin/handoffs");
}

// --- PATCH endpoints ---

export async function updateOrderStatus(
  id: string,
  body: { status: string; eta_minutes?: number }
) {
  if (USE_MOCKS) {
    const data = await loadFixture<typeof mockOrderPatch>("admin_order_patch");
    return {
      ...data,
      order_id: id,
      status: body.status,
      ...(body.eta_minutes !== undefined ? { eta_minutes: body.eta_minutes } : {}),
    };
  }
  return request<typeof mockOrderPatch>(`/admin/orders/${id}`, {
    method: "PATCH",
    body: JSON.stringify(body),
  });
}

export async function toggleMenuAvailability(id: string, available: boolean) {
  if (USE_MOCKS) {
    const data = await loadFixture<typeof mockMenuPatch>("admin_menu_patch");
    return { ...data, id, available };
  }
  return request<typeof mockMenuPatch>(`/admin/menu/${id}`, {
    method: "PATCH",
    body: JSON.stringify({ available }),
  });
}

export async function handleHandoff(
  id: string,
  body: { action: "approve" | "reject" | "modify"; [key: string]: unknown }
) {
  if (USE_MOCKS) {
    const data = await loadFixture<typeof mockHandoffPatch>(
      "admin_handoff_patch"
    );
    const status =
      body.action === "approve"
        ? "approved"
        : body.action === "reject"
          ? "rejected"
          : "modified";
    return { ...data, handoff_id: id, action: body.action, status };
  }
  return request<typeof mockHandoffPatch>(`/admin/handoffs/${id}`, {
    method: "PATCH",
    body: JSON.stringify(body),
  });
}

export async function updatePurchaseOrder(id: string, status: string) {
  if (USE_MOCKS) {
    const data = await loadFixture<typeof mockPurchaseOrder>(
      "admin_purchase_order"
    );
    return { ...data, purchase_order_id: id, status };
  }
  return request<typeof mockPurchaseOrder>(`/admin/purchase-orders/${id}`, {
    method: "PATCH",
    body: JSON.stringify({ status }),
  });
}

// --- POST endpoints ---

export async function queryAnalytics(question: string) {
  if (USE_MOCKS) {
    const data = await loadFixture<typeof mockAnalyticsQuery>(
      "admin_analytics_query"
    );
    return { ...data, question };
  }
  return request<typeof mockAnalyticsQuery>("/admin/analytics/query", {
    method: "POST",
    body: JSON.stringify({ question }),
  });
}

export async function createPurchaseOrder(body: Record<string, unknown>) {
  if (USE_MOCKS) {
    const data = await loadFixture<typeof mockPurchaseOrder>(
      "admin_purchase_order"
    );
    return { ...data, ...body };
  }
  return request<typeof mockPurchaseOrder>("/admin/purchase-orders", {
    method: "POST",
    body: JSON.stringify(body),
  });
}

export async function adjustInventory(
  ingredientId: string,
  body: { type: "in" | "out" | "wastage"; qty: number; reason?: string }
) {
  if (USE_MOCKS) {
    return { ok: true, ingredient_id: ingredientId, adjusted: body };
  }
  return request<{ ok: boolean; ingredient_id: string; adjusted: typeof body }>(
    `/admin/inventory/${ingredientId}/adjust`,
    {
      method: "POST",
      body: JSON.stringify(body),
    }
  );
}

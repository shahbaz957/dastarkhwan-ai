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
const ADMIN_TOKEN_KEY = "dastarkhwan_admin_token";

export function getStoredAdminToken(): string | null {
  if (typeof window === "undefined") return null;
  return window.localStorage.getItem(ADMIN_TOKEN_KEY);
}

export function setStoredAdminToken(token: string | null) {
  if (typeof window === "undefined") return;
  if (token) {
    window.localStorage.setItem(ADMIN_TOKEN_KEY, token);
  } else {
    window.localStorage.removeItem(ADMIN_TOKEN_KEY);
  }
}

async function request<T>(path: string, options?: RequestInit): Promise<T> {
  const token = getStoredAdminToken();
  let res: Response;
  try {
    res = await fetch(`${API_URL}${path}`, {
      cache: "no-store",
      credentials: "include",
      ...options,
      headers: {
        ...(options?.body ? { "Content-Type": "application/json" } : {}),
        ...(token ? { Authorization: `Bearer ${token}` } : {}),
        ...options?.headers,
      },
    });
  } catch {
    throw new Error(
      `Cannot connect to backend API (${API_URL}). Please start the FastAPI server.`
    );
  }

  if (res.status === 401 && path !== "/admin/auth/login") {
    setStoredAdminToken(null);
    if (typeof window !== "undefined" && !window.location.pathname.startsWith("/admin/login")) {
      const next = encodeURIComponent(window.location.pathname + window.location.search);
      window.location.replace(`/admin/login?next=${next}`);
    }
    throw new Error("Admin login required");
  }

  if (!res.ok) {
    let message = `Request failed (${res.status}) for ${path}`;
    try {
      const data = (await res.json()) as { detail?: string };
      if (data?.detail) message = data.detail;
    } catch {
      // keep default message
    }
    throw new Error(message);
  }

  return res.json() as Promise<T>;
}

// --- Auth endpoints ---

export async function adminLogin(username: string, password: string) {
  const data = await request<{
    ok: boolean;
    username: string;
    token: string;
    expires_in: number;
  }>("/admin/auth/login", {
    method: "POST",
    body: JSON.stringify({ username, password }),
  });
  setStoredAdminToken(data.token);
  return data;
}

export async function getAdminSession() {
  const token = getStoredAdminToken();
  try {
    const res = await fetch(`${API_URL}/admin/auth/me`, {
      cache: "no-store",
      credentials: "include",
      headers: token ? { Authorization: `Bearer ${token}` } : {},
    });
    if (!res.ok) {
      setStoredAdminToken(null);
      return null;
    }
    return (await res.json()) as { ok: boolean; username: string };
  } catch {
    return null;
  }
}

export async function adminLogout() {
  try {
    await fetch(`${API_URL}/admin/auth/logout`, {
      method: "POST",
      credentials: "include",
    });
  } catch {
    // ignore network errors on logout
  } finally {
    setStoredAdminToken(null);
  }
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
  body: { status: string; eta_minutes?: number; scheduled_for?: string | null }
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

// --- New CRUD & Agentic Endpoints ---

export type PurchaseOrderItem = {
  ingredient_id: string;
  name: string;
  qty: number;
  unit: string;
  supplier: string;
  reason?: string;
};

export type PurchaseOrderRecord = {
  purchase_order_id: string;
  status: string;
  created_by: string;
  items: PurchaseOrderItem[];
  requires_admin_approval: boolean;
};

export async function getPurchaseOrders() {
  if (USE_MOCKS) {
    const data = await loadFixture<typeof mockPurchaseOrder>("admin_purchase_order");
    return { purchase_orders: [data as PurchaseOrderRecord] };
  }
  return request<{ purchase_orders: PurchaseOrderRecord[] }>("/admin/purchase-orders");
}

export async function deletePurchaseOrder(id: string) {
  if (USE_MOCKS) return { ok: true, purchase_order_id: id };
  return request<{ ok: boolean; purchase_order_id: string }>(`/admin/purchase-orders/${id}`, {
    method: "DELETE",
  });
}

export async function createMenuItem(body: {
  id?: string;
  name: string;
  price: number;
  category: string;
  available?: boolean;
  type?: string;
  prep_time_minutes?: number;
  allergens?: string[];
  aliases?: string[];
  tags?: string[];
}) {
  return request<Record<string, unknown>>("/admin/menu", {
    method: "POST",
    body: JSON.stringify(body),
  });
}

export async function updateMenuItem(
  id: string,
  body: {
    name?: string;
    price?: number;
    category?: string;
    available?: boolean;
    prep_time_minutes?: number;
    allergens?: string[];
    aliases?: string[];
    tags?: string[];
  }
) {
  return request<Record<string, unknown>>(`/admin/menu/${id}`, {
    method: "PATCH",
    body: JSON.stringify(body),
  });
}

export async function deleteMenuItem(id: string) {
  return request<{ ok: boolean; id: string }>(`/admin/menu/${id}`, {
    method: "DELETE",
  });
}

export type RecipeLineRecord = {
  ingredient_id: string;
  name?: string;
  unit?: string;
  qty: number;
};

export async function getRecipe(itemId: string) {
  return request<{ item_id: string; lines: RecipeLineRecord[] }>(
    `/admin/recipes/${itemId}`
  );
}

export async function saveRecipe(
  itemId: string,
  lines: { ingredient_id: string; qty: number }[]
) {
  return request<{ item_id: string; lines: RecipeLineRecord[] }>(
    `/admin/recipes/${itemId}`,
    {
      method: "PUT",
      body: JSON.stringify({ lines }),
    }
  );
}

export async function deleteRecipe(itemId: string) {
  return request<{ ok: boolean; item_id: string; deleted: number }>(
    `/admin/recipes/${itemId}`,
    { method: "DELETE" }
  );
}

export async function createIngredient(body: {
  ingredient_id: string;
  name: string;
  unit: string;
  stock: number;
  low_threshold: number;
  expiry_date?: string;
  supplier?: string;
}) {
  return request<Record<string, unknown>>("/admin/inventory", {
    method: "POST",
    body: JSON.stringify(body),
  });
}

export async function updateIngredient(
  id: string,
  body: {
    name?: string;
    unit?: string;
    low_threshold?: number;
    expiry_date?: string;
    supplier?: string;
  }
) {
  return request<Record<string, unknown>>(`/admin/inventory/${id}`, {
    method: "PATCH",
    body: JSON.stringify(body),
  });
}

export async function deleteIngredient(id: string) {
  return request<{ ok: boolean; ingredient_id: string }>(`/admin/inventory/${id}`, {
    method: "DELETE",
  });
}

export async function updateReservation(
  id: string,
  body: { status?: string; date?: string; time?: string; party_size?: number }
) {
  return request<Record<string, unknown>>(`/admin/reservations/${id}`, {
    method: "PATCH",
    body: JSON.stringify(body),
  });
}

export async function deleteReservation(id: string) {
  return request<{ ok: boolean; reservation_id: string }>(`/admin/reservations/${id}`, {
    method: "DELETE",
  });
}

export type FeedbackRecord = {
  id: number;
  order_id: string;
  rating: number;
  tags: string[];
  failure_tags: string[];
  status: string;
};

export async function getAdminFeedback() {
  if (USE_MOCKS) return { feedback: [] as FeedbackRecord[] };
  return request<{ feedback: FeedbackRecord[] }>("/admin/feedback");
}

export async function updateFeedbackStatus(id: number, status: "recorded" | "reviewed" | "resolved") {
  return request<FeedbackRecord>(`/admin/feedback/${id}`, {
    method: "PATCH",
    body: JSON.stringify({ status }),
  });
}

export type TraceRecord = {
  id: number;
  session_id: string;
  timestamp: string;
  user_message: string | null;
  agent_reply: string | null;
  evaluation: { failure_category?: string; [key: string]: unknown };
  passed: boolean;
};

export async function getAgentTraces(params?: { passed?: boolean; failure_category?: string }) {
  const qs = new URLSearchParams();
  if (params?.passed !== undefined) qs.set("passed", String(params.passed));
  if (params?.failure_category) qs.set("failure_category", params.failure_category);
  const query = qs.toString() ? `?${qs.toString()}` : "";
  return request<{ traces: TraceRecord[] }>(`/admin/traces${query}`);
}

export type AliasSuggestion = {
  item_id: string;
  item_name: string;
  suggested_alias: string;
  source_message: string;
  trace_id: number;
};

export async function getAliasSuggestions() {
  return request<{ suggestions: AliasSuggestion[] }>("/admin/agent/alias-suggestions");
}

export type AuditLogRecord = {
  id: number;
  actor: string;
  agent_name: string | null;
  tool_name: string;
  entity_type: string;
  entity_id: string | null;
  action: string;
  summary: string;
  undone: boolean;
  created_at: string;
};

export async function getAuditLogs() {
  return request<{ logs: AuditLogRecord[] }>("/admin/audit-logs");
}

export async function undoAuditLog(id: number) {
  return request<{ ok: boolean; undone_log_id: number; summary: string }>(
    `/admin/audit-logs/${id}/undo`,
    { method: "POST" }
  );
}

export type DailyBriefing = {
  date: string;
  revenue: number;
  average_order_value: number;
  active_orders: number;
  feedback_average: number;
  pending_approvals: number;
  pending_handoffs: number;
  draft_purchase_orders: number;
  low_stock_count: number;
  expired_count: number;
  failed_traces_count: number;
  highlights: string[];
  warnings: string[];
};

export async function getDailyBriefing() {
  return request<DailyBriefing>("/admin/agent/briefing");
}

export type DealBlocker = {
  type: string;
  item_id?: string;
  item_name?: string;
  ingredient_id?: string;
  ingredient_name?: string;
  unit?: string;
  stock?: number;
  low_threshold?: number;
  suggested_add_qty?: number;
  message: string;
};

export type DealProposal = {
  id: string;
  name: string;
  strategy?: string;
  category: string;
  item_ids: string[];
  items: { id: string; name: string; price: number }[];
  normal_price: number;
  deal_price: number;
  savings: number;
  discount_pct: number;
  current_aov: number;
  projected_aov_lift: number;
  slots: { name: string; label: string; options: string[]; qty: number }[];
  prep_time_minutes: number;
  ready_to_publish: boolean;
  reason: string;
  stock_readiness: {
    ready: boolean;
    blockers: DealBlocker[];
    swap_candidates: { item_id: string; name: string; price: number }[];
  };
};

export type AgentChatResponse = {
  agent_name: string;
  reply: string;
  steps: string[];
  tools_called: string[];
  deal_proposal?: DealProposal;
  deal_proposals?: DealProposal[];
  pending_action?: {
    action_type: string;
    label: string;
    payload: Record<string, unknown>;
    blocked: boolean;
  } | null;
  alias_suggestions?: AliasSuggestion[];
};

export async function sendAdminAgentChat(message: string) {
  return request<AgentChatResponse>("/admin/agent/chat", {
    method: "POST",
    body: JSON.stringify({ message }),
  });
}

export async function executeAdminAgentAction(
  action_type: string,
  payload: Record<string, unknown>
) {
  return request<{ ok: boolean; action_type: string; result: Record<string, unknown> }>(
    "/admin/agent/execute",
    {
      method: "POST",
      body: JSON.stringify({ action_type, payload }),
    }
  );
}

export async function recheckDealStock(body: {
  item_ids: string[];
  name?: string;
  discount_pct?: number;
}) {
  return request<DealProposal>("/admin/agent/deals/check-stock", {
    method: "POST",
    body: JSON.stringify(body),
  });
}

export async function transcribeAdminVoice(audioBlob: Blob, lang = "en") {
  const form = new FormData();
  form.append("file", audioBlob, "admin-voice.webm");
  form.append("lang", lang);
  const res = await fetch(`${API_URL}/voice/transcribe`, {
    method: "POST",
    body: form,
  });
  if (!res.ok) {
    let detail = `Voice transcription failed (${res.status})`;
    try {
      const err = (await res.json()) as { detail?: string };
      if (err.detail) detail = err.detail;
    } catch {
      // ignore parse errors
    }
    throw new Error(detail);
  }
  return (await res.json()) as { text: string };
}

export async function speakAdminReply(text: string, lang = "en") {
  const res = await fetch(`${API_URL}/voice/speak`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ text, lang }),
  });
  if (!res.ok) {
    let detail = `Voice synthesis failed (${res.status})`;
    try {
      const err = (await res.json()) as { detail?: string };
      if (err.detail) detail = err.detail;
    } catch {
      // ignore parse errors
    }
    throw new Error(detail);
  }
  return res.blob();
}

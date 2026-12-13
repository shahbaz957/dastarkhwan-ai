export interface MenuModifier {
  name: string;
  options: string[];
  required: boolean;
  default: string;
}

export interface DealSlotChoice {
  item_id: string;
  price_delta: number;
}

export interface DealSlot {
  slot_id: string;
  label: string;
  required: boolean;
  choices: DealSlotChoice[];
}

export interface MenuItem {
  id: string;
  name: string;
  price: number;
  category: string;
  available: boolean;
  allergens: string[];
  modifiers: MenuModifier[];
  type: "item" | "deal";
  aliases: string[];
  tags: string[];
  prep_time_minutes: number;
  slots?: DealSlot[];
}

export interface MenuResponse {
  items: MenuItem[];
}

export interface CartItem {
  item_id: string;
  name: string;
  qty: number;
  modifiers: Record<string, string>;
  selections: Record<string, string>;
  person_label: string | null;
  unit_price: number;
  line_total: number;
}

export interface Cart {
  items: CartItem[];
  subtotal: number;
  tax: number;
  total: number;
}

export interface EvaluationResult {
  passed: boolean;
  mismatches: string[];
}

export interface ChatRequest {
  session_id: string;
  message: string;
  channel: "text" | "voice";
  interrupted?: boolean;
  reply_language?: "ur" | "en";
  input_language?: "ur" | "en";
}

export interface ChatResponse {
  session_id: string;
  reply_text: string;
  cart: Cart;
  needs_confirmation: boolean;
  order_id: string | null;
  order_status: string | null;
  handoff: boolean;
  handoff_reason: string | null;
  clarification_count: number;
  eta_minutes: number | null;
  scheduled_for: string | null;
  recovered_session: boolean;
  evaluation?: EvaluationResult | null;
  pickup_code?: string | null;
}

export interface OrderConfirmRequest {
  session_id: string;
  scheduled_for?: string | null;
  order_type?: "immediate" | "pickup";
}

export interface OrderConfirmResponse {
  order_id: string | null;
  status: string;
  eta_minutes: number | null;
  can_cancel: boolean;
  can_change: boolean;
  scheduled_for: string | null;
  pickup_code?: string | null;
  order_type?: string | null;
  evaluation?: EvaluationResult | null;
}

export interface OrderStatusResponse {
  order_id: string;
  status: string;
  eta_minutes: number | null;
  can_cancel: boolean;
  can_change: boolean;
  scheduled_for: string | null;
  pickup_code?: string | null;
  order_type?: string | null;
  items: CartItem[];
  subtotal: number;
  tax: number;
  total: number;
}

export interface OrderCancelResponse {
  order_id: string;
  status: string;
  can_cancel: boolean;
  can_change: boolean;
}

export interface ReservationRequest {
  name: string;
  phone: string;
  date: string;
  time: string;
  party_size: number;
}

export interface ReservationResponse {
  reservation_id: string;
  status: string;
  starts_at: string;
  readback: string;
}

export interface FeedbackRequest {
  order_id: string;
  rating: number;
  tags: string[];
  comment?: string;
}

export interface FeedbackResponse {
  order_id: string;
  rating: number;
  tags: string[];
  failure_tags: string[];
  status: string;
}

export interface ChatMessage {
  id: string;
  role: "user" | "assistant" | "system";
  text: string;
  channel?: "text" | "voice";
  interrupted?: boolean;
  timestamp: string;
  handoff?: boolean;
  handoff_reason?: string | null;
  needs_confirmation?: boolean;
  eta_minutes?: number | null;
  scheduled_for?: string | null;
}

export interface VoiceBridgeProps {
  sessionId: string;
  lastReplyText: string | null;
  onTranscript: (
    text: string,
    opts?: { interrupted?: boolean }
  ) => Promise<string | null>;
  onVoiceRating?: (rating: number, tags?: string[]) => Promise<void>;
  disabled?: boolean;
}

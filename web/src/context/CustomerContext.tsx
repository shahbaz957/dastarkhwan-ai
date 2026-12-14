"use client";

import React, {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useRef,
  useState,
} from "react";
import * as api from "@/lib/api";
import {
  readVoiceInputLang,
  readVoiceOutputLang,
  toApiSpeechLang,
} from "@/features/voice/languagePrefs";
import {
  appendStreamingTtsChunk,
  beginStreamingTts,
  cancelStreamingTts,
  endStreamingTts,
} from "@/features/voice/ttsStream";
import {
  appendSyncedChunkAudio,
  beginSyncedChunk,
  cancelSyncedChunkTts,
  endSyncedChunk,
  waitSyncedChunkPlayback,
} from "@/features/voice/syncedChunkTts";
import { speakText } from "@/features/voice/tts";
import { cancelQueuedSpeech, speakTextQueued } from "@/features/voice/ttsQueue";
import { sendChatWebSocket, type AgentActivityStep } from "@/lib/chatWs";
import type {
  Cart,
  ChatMessage,
  MenuItem,
  OrderConfirmResponse,
} from "@/types/customer";

const STORAGE_KEYS = {
  sessionId: "dastarkhwan_session_id",
  cart: "dastarkhwan_cart",
  messages: "dastarkhwan_messages",
  orders: "dastarkhwan_orders",
  people: "dastarkhwan_people",
  meta: "dastarkhwan_meta",
};

const EMPTY_CART: Cart = { items: [], subtotal: 0, tax: 0, total: 0 };

export interface TrackedOrder {
  order_id: string;
  status: string;
  eta_minutes: number | null;
  scheduled_for: string | null;
  pickup_code?: string | null;
  order_type?: string | null;
  created_at: string;
  feedback_submitted?: boolean;
}

interface CustomerContextValue {
  sessionId: string;
  menu: MenuItem[];
  menuLoading: boolean;
  menuError: string | null;
  refreshMenu: () => Promise<void>;

  cart: Cart;
  messages: ChatMessage[];
  chatLoading: boolean;
  chatError: string | null;
  agentSteps: AgentActivityStep[];
  agentTurnStartedAt: number | null;
  voiceActivityPhase: "idle" | "preparing" | "playing";
  lastReplyText: string | null;
  lastReplySeq: number;

  needsConfirmation: boolean;
  handoffActive: boolean;
  handoffReason: string | null;
  etaMinutes: number | null;
  scheduledFor: string | null;
  pickupCode: string | null;
  recoveredSession: boolean;
  dismissRecoveredBanner: () => void;
  startFreshSession: () => void;

  // Group ordering (Module 5)
  people: string[];
  activePerson: string | null;
  setActivePerson: (person: string | null) => void;
  addPerson: (name?: string) => string;

  // Advance pickup / Order for later (Module 6)
  scheduledPickerValue: string;
  setScheduledPickerValue: (val: string) => void;
  clearScheduledPicker: () => void;

  // Cart drawer UI
  cartOpen: boolean;
  setCartOpen: (open: boolean) => void;

  // Core actions (Single owner of POST /chat)
  sendChatMessage: (
    text: string,
    channel?: "text" | "voice",
    opts?: { interrupted?: boolean }
  ) => Promise<void>;
  confirmCurrentOrder: () => Promise<OrderConfirmResponse | null>;
  startOrderEdit: (orderId: string) => Promise<void>;
  confirmLoading: boolean;
  confirmError: string | null;

  // Active & advance orders
  trackedOrders: TrackedOrder[];
  updateTrackedOrder: (orderId: string, patch: Partial<TrackedOrder>) => void;
  submitOrderFeedback: (
    orderId: string,
    rating: number,
    tags: string[],
    comment?: string
  ) => Promise<void>;
}

const CustomerContext = createContext<CustomerContextValue | null>(null);

function generateSessionId(): string {
  if (typeof crypto !== "undefined" && "randomUUID" in crypto) {
    return `sess_${crypto.randomUUID().slice(0, 12)}`;
  }
  return `sess_${Date.now()}_${Math.random().toString(36).slice(2, 8)}`;
}

export function CustomerProvider({ children }: { children: React.ReactNode }) {
  const [hydrated, setHydrated] = useState(false);
  const [sessionId, setSessionId] = useState<string>("");
  const currentSession = useRef("");

  const [menu, setMenu] = useState<MenuItem[]>([]);
  const [menuLoading, setMenuLoading] = useState<boolean>(true);
  const [menuError, setMenuError] = useState<string | null>(null);

  const [cart, setCart] = useState<Cart>(EMPTY_CART);
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const chatInFlight = useRef(false);
  const confirmInFlight = useRef(false);
  const [chatLoading, setChatLoading] = useState<boolean>(false);
  const [chatError, setChatError] = useState<string | null>(null);
  const [agentSteps, setAgentSteps] = useState<AgentActivityStep[]>([]);
  const [agentTurnStartedAt, setAgentTurnStartedAt] = useState<number | null>(
    null
  );
  const [voiceActivityPhase, setVoiceActivityPhase] = useState<
    "idle" | "preparing" | "playing"
  >("idle");

  const upsertAgentStep = useCallback((step: AgentActivityStep) => {
    setAgentSteps((prev) => {
      const idx = prev.findIndex((s) => s.id === step.id);
      if (idx >= 0) {
        const next = [...prev];
        next[idx] = step;
        return next;
      }
      return [...prev, step];
    });
  }, []);
  const [lastReplyText, setLastReplyText] = useState<string | null>(null);
  const [lastReplySeq, setLastReplySeq] = useState<number>(0);

  const [needsConfirmation, setNeedsConfirmation] = useState<boolean>(false);
  const [handoffActive, setHandoffActive] = useState<boolean>(false);
  const [handoffReason, setHandoffReason] = useState<string | null>(null);
  const [etaMinutes, setEtaMinutes] = useState<number | null>(null);
  const [scheduledFor, setScheduledFor] = useState<string | null>(null);
  const [pickupCode, setPickupCode] = useState<string | null>(null);
  const [recoveredSession, setRecoveredSession] = useState<boolean>(false);

  const [people, setPeople] = useState<string[]>(["Person 1"]);
  const [activePerson, setActivePerson] = useState<string | null>(null);
  const [scheduledPickerValue, setScheduledPickerValue] = useState<string>("");

  const [cartOpen, setCartOpen] = useState<boolean>(false);
  const [confirmLoading, setConfirmLoading] = useState<boolean>(false);
  const [confirmError, setConfirmError] = useState<string | null>(null);
  const [trackedOrders, setTrackedOrders] = useState<TrackedOrder[]>([]);

  // Restore session & cart from localStorage after mount (prevents SSR mismatch)
  useEffect(() => {
    try {
      let sid = localStorage.getItem(STORAGE_KEYS.sessionId);
      const isReturning = Boolean(sid);
      if (!sid) {
        sid = generateSessionId();
        localStorage.setItem(STORAGE_KEYS.sessionId, sid);
      }
      currentSession.current = sid;
      setSessionId(sid);

      const savedCart = localStorage.getItem(STORAGE_KEYS.cart);
      if (savedCart) {
        const parsedCart = JSON.parse(savedCart) as Cart;
        setCart(parsedCart);
        if (isReturning && parsedCart.items?.length > 0) {
          setRecoveredSession(true);
        }
      }

      const savedMsgs = localStorage.getItem(STORAGE_KEYS.messages);
      if (savedMsgs) {
        setMessages(JSON.parse(savedMsgs) as ChatMessage[]);
      }

      const savedOrders = localStorage.getItem(STORAGE_KEYS.orders);
      if (savedOrders) {
        const parsed = JSON.parse(savedOrders) as TrackedOrder[];
        setTrackedOrders(
          parsed.filter((o) => api.isTrackableOrderId(o.order_id))
        );
      }

      const savedPeople = localStorage.getItem(STORAGE_KEYS.people);
      if (savedPeople) {
        setPeople(JSON.parse(savedPeople) as string[]);
      }

      const savedMeta = localStorage.getItem(STORAGE_KEYS.meta);
      if (savedMeta) {
        const meta = JSON.parse(savedMeta);
        setNeedsConfirmation(Boolean(meta.needsConfirmation));
        setEtaMinutes(meta.etaMinutes ?? null);
        setScheduledFor(meta.scheduledFor ?? null);
        setPickupCode(meta.pickupCode ?? null);
        setHandoffActive(Boolean(meta.handoffActive));
        setHandoffReason(meta.handoffReason ?? null);
      }
    } catch {
      const sid = generateSessionId();
      currentSession.current = sid;
      setSessionId(sid);
    } finally {
      setHydrated(true);
    }
  }, []);

  // Persist state to localStorage so page refresh always recovers the cart
  useEffect(() => {
    if (!hydrated) return;
    try {
      localStorage.setItem(STORAGE_KEYS.cart, JSON.stringify(cart));
      localStorage.setItem(STORAGE_KEYS.messages, JSON.stringify(messages));
      localStorage.setItem(STORAGE_KEYS.orders, JSON.stringify(trackedOrders));
      localStorage.setItem(STORAGE_KEYS.people, JSON.stringify(people));
      localStorage.setItem(
        STORAGE_KEYS.meta,
        JSON.stringify({
          needsConfirmation,
          etaMinutes,
          scheduledFor,
          pickupCode,
          handoffActive,
          handoffReason,
        })
      );
    } catch {
      // ignore storage quota errors
    }
  }, [
    hydrated,
    cart,
    messages,
    trackedOrders,
    people,
    needsConfirmation,
    etaMinutes,
    scheduledFor,
    pickupCode,
    handoffActive,
    handoffReason,
  ]);

  const refreshMenu = useCallback(async () => {
    setMenuLoading(true);
    setMenuError(null);
    try {
      const res = await api.getMenu();
      setMenu(res.items || []);
    } catch (err) {
      setMenuError(
        err instanceof Error ? err.message : "Failed to load menu."
      );
    } finally {
      setMenuLoading(false);
    }
  }, []);

  useEffect(() => {
    refreshMenu();
  }, [refreshMenu]);

  const dismissRecoveredBanner = useCallback(() => {
    setRecoveredSession(false);
  }, []);

  const startFreshSession = useCallback(() => {
    // Never abandon a request that may be placing an order.
    if (chatInFlight.current || confirmInFlight.current) return;
    cancelStreamingTts();
    cancelSyncedChunkTts();
    cancelQueuedSpeech();
    setAgentSteps([]);
    setAgentTurnStartedAt(null);
    setVoiceActivityPhase("idle");
    const newSid = generateSessionId();
    currentSession.current = newSid;
    try {
      // Reset only session-scoped data; preserve placed order history.
      localStorage.removeItem(STORAGE_KEYS.cart);
      localStorage.removeItem(STORAGE_KEYS.messages);
      localStorage.removeItem(STORAGE_KEYS.meta);
      localStorage.removeItem(STORAGE_KEYS.people);
      localStorage.setItem(STORAGE_KEYS.sessionId, newSid);
    } catch {
      // The new session can still run in memory if storage is unavailable.
    }
    setSessionId(newSid);
    setCart(EMPTY_CART);
    setMessages([]);
    setNeedsConfirmation(false);
    setHandoffActive(false);
    setHandoffReason(null);
    setEtaMinutes(null);
    setScheduledFor(null);
    setPickupCode(null);
    setScheduledPickerValue("");
    setRecoveredSession(false);
    setLastReplyText(null);
    setChatError(null);
    setConfirmError(null);
    setPeople(["Person 1"]);
    setActivePerson(null);
    setCartOpen(false);
  }, []);

  const addPerson = useCallback(
    (name?: string) => {
      const cleaned = name?.trim();
      const label = cleaned || `Person ${people.length + 1}`;
      setPeople((prev) => (prev.includes(label) ? prev : [...prev, label]));
      setActivePerson(label);
      return label;
    },
    [people.length]
  );

  const clearScheduledPicker = useCallback(() => {
    setScheduledPickerValue("");
    setScheduledFor(null);
  }, []);

  const updateTrackedOrder = useCallback(
    (orderId: string, patch: Partial<TrackedOrder>) => {
      setTrackedOrders((prev) =>
        prev.map((o) => (o.order_id === orderId ? { ...o, ...patch } : o))
      );
    },
    []
  );

  // Single owner of POST /chat (both typed text and Hafiz Talal's voice transcripts)
  const sendChatMessage = useCallback(
    async (
      text: string,
      channel: "text" | "voice" = "text",
      opts?: { interrupted?: boolean }
    ) => {
      const trimmed = text.trim();
      if (
        !trimmed ||
        chatInFlight.current ||
        confirmInFlight.current ||
        !sessionId ||
        sessionId !== currentSession.current ||
        handoffActive
      ) {
        return;
      }

      if (opts?.interrupted) {
        cancelStreamingTts();
        cancelSyncedChunkTts();
        cancelQueuedSpeech();
      }

      chatInFlight.current = true;
      const sid = sessionId;

      setChatError(null);
      const userMsg: ChatMessage = {
        id: `u_${Date.now()}_${Math.random().toString(36).slice(2, 6)}`,
        role: "user",
        text: trimmed,
        channel,
        interrupted: opts?.interrupted,
        timestamp: new Date().toISOString(),
      };
      setMessages((prev) => [...prev, userMsg]);
      setChatLoading(true);
      setAgentSteps([]);
      setAgentTurnStartedAt(Date.now());
      setVoiceActivityPhase("idle");

      const chatPayload = {
        session_id: sid,
        message: trimmed,
        channel,
        ...(opts?.interrupted ? { interrupted: true } : {}),
        input_language: toApiSpeechLang(readVoiceInputLang()),
        reply_language: toApiSpeechLang(readVoiceOutputLang()),
      } as const;

      let streamingAssistId: string | null = null;
      let usedSyncedChunks = false;

      const applyChatMeta = (res: Awaited<ReturnType<typeof api.sendChat>>) => {
        if (res.session_id && res.session_id !== sid) {
          currentSession.current = res.session_id;
          setSessionId(res.session_id);
          try { localStorage.setItem(STORAGE_KEYS.sessionId, res.session_id); } catch { /* storage unavailable */ }
        }

        if (res.cart) {
          setCart(res.cart);
          const backendLabels = res.cart.items
            .map((i) => i.person_label)
            .filter((l): l is string => Boolean(l));
          if (backendLabels.length > 0) {
            setPeople((prev) => Array.from(new Set([...prev, ...backendLabels])));
          }
        }

        setNeedsConfirmation(Boolean(res.needs_confirmation));
        setHandoffActive(Boolean(res.handoff));
        setHandoffReason(res.handoff_reason ?? null);
        setEtaMinutes(res.eta_minutes ?? null);
        if (res.scheduled_for !== undefined) {
          setScheduledFor(res.scheduled_for);
        }
        if (res.pickup_code !== undefined) {
          setPickupCode(res.pickup_code ?? null);
        }
        if (res.recovered_session) {
          setRecoveredSession(true);
        }

        if (api.isTrackableOrderId(res.order_id)) {
          const orderId = res.order_id;
          setTrackedOrders((prev) => {
            const existing = prev.find((o) => o.order_id === orderId);
            if (existing) {
              return prev.map((o) =>
                o.order_id === orderId
                  ? {
                      ...o,
                      status: res.order_status || o.status,
                      eta_minutes: res.order_status === "cancelled" ? null : (res.eta_minutes ?? o.eta_minutes),
                      scheduled_for: res.scheduled_for ?? o.scheduled_for,
                      pickup_code: res.pickup_code ?? o.pickup_code,
                    }
                  : o
              );
            }
            return [
              {
                order_id: orderId,
                status: res.order_status || "placed",
                eta_minutes: res.eta_minutes ?? null,
                scheduled_for: res.scheduled_for ?? null,
                pickup_code: res.pickup_code ?? null,
                order_type: res.scheduled_for ? "pickup" : "immediate",
                created_at: new Date().toISOString(),
              },
              ...prev,
            ];
          });
          if (!res.needs_confirmation) {
            setNeedsConfirmation(false);
            setCart(EMPTY_CART);
            setScheduledFor(null);
            setScheduledPickerValue("");
            setPickupCode(null);
            setHandoffActive(false);
            setHandoffReason(null);
          }
        }
      };

      const applyChatResponse = (res: Awaited<ReturnType<typeof api.sendChat>>) => {
        applyChatMeta(res);
        setLastReplyText(res.reply_text);
        setLastReplySeq((n) => n + 1);

        const meta = {
          handoff: res.handoff,
          handoff_reason: res.handoff_reason,
          needs_confirmation: res.needs_confirmation,
          eta_minutes: res.eta_minutes,
          scheduled_for: res.scheduled_for,
        };

        if (streamingAssistId) {
          setMessages((prev) =>
            prev.map((m) =>
              m.id === streamingAssistId
                ? { ...m, text: res.reply_text, ...meta }
                : m
            )
          );
          streamingAssistId = null;
          return;
        }

        const botMsg: ChatMessage = {
          id: `a_${Date.now()}_${Math.random().toString(36).slice(2, 6)}`,
          role: "assistant",
          text: res.reply_text,
          timestamp: new Date().toISOString(),
          ...meta,
        };
        setMessages((prev) => [...prev, botMsg]);
      };

      const clearAgentTurn = () => {
        if (currentSession.current !== sid) return;
        cancelStreamingTts();
        cancelSyncedChunkTts();
        cancelQueuedSpeech();
        setAgentSteps([]);
        setAgentTurnStartedAt(null);
        setVoiceActivityPhase("idle");
      };

      const runVoiceReply = (replyText: string, queued = false) => {
        if (currentSession.current !== sid) return;
        if (channel !== "voice" || !replyText.trim()) return;
        const ttsLang = readVoiceOutputLang();
        setVoiceActivityPhase("preparing");
        const onStartPlay = () => setVoiceActivityPhase("playing");
        const play = queued
          ? speakTextQueued(replyText, ttsLang, { onStartPlay })
          : speakText(replyText, ttsLang, { onStartPlay });
        void play.then(() => setVoiceActivityPhase("playing")).finally(clearAgentTurn);
      };

      try {
        let res: Awaited<ReturnType<typeof api.sendChat>>;

        let usedWsTts = false;
        let wsTtsFailed = false;
        let lastTtsOkIndex = -1;
        if (!api.USE_MOCKS) {
          try {
            res = await sendChatWebSocket(chatPayload, {
              onStep: upsertAgentStep,
              onReplyMeta: (meta) => {
                applyChatMeta(meta as Awaited<ReturnType<typeof api.sendChat>>);
                streamingAssistId = `a_${Date.now()}_stream`;
                setMessages((prev) => [
                  ...prev,
                  {
                    id: streamingAssistId!,
                    role: "assistant",
                    text: "",
                    timestamp: new Date().toISOString(),
                    handoff: meta.handoff,
                    handoff_reason: meta.handoff_reason ?? undefined,
                    needs_confirmation: meta.needs_confirmation,
                    eta_minutes: meta.eta_minutes ?? undefined,
                    scheduled_for: meta.scheduled_for ?? undefined,
                  },
                ]);
              },
              onStreamBegin: ({ syncedVoice }) => {
                usedSyncedChunks = syncedVoice;
                if (syncedVoice) {
                  usedWsTts = true;
                  cancelSyncedChunkTts();
                }
              },
              onTextChunk: (_index, text) => {
                if (!streamingAssistId || !text) return;
                setMessages((prev) =>
                  prev.map((m) => {
                    if (m.id !== streamingAssistId) return m;
                    const gap = m.text && !m.text.endsWith(" ") && !text.startsWith(" ") ? " " : "";
                    return { ...m, text: `${m.text}${gap}${text}` };
                  })
                );
              },
              onStreamEnd: () => {
                // Text is complete here; TTS may still follow. Do not clear voice UI yet.
                if (!usedSyncedChunks && channel === "text") {
                  clearAgentTurn();
                }
              },
              onReply: (full) => {
                // Full menu text must appear before slow TTS finishes (reply arrives
                // after all text_chunks, before tts_* in the text-first protocol).
                applyChatMeta(full);
                setLastReplyText(full.reply_text);
                setLastReplySeq((n) => n + 1);
                if (streamingAssistId) {
                  setMessages((prev) =>
                    prev.map((m) =>
                      m.id === streamingAssistId
                        ? {
                            ...m,
                            text: full.reply_text,
                            handoff: full.handoff,
                            handoff_reason: full.handoff_reason,
                            needs_confirmation: full.needs_confirmation,
                            eta_minutes: full.eta_minutes,
                            scheduled_for: full.scheduled_for,
                          }
                        : m
                    )
                  );
                }
              },
              onTtsChunkBegin: (index) => {
                usedWsTts = true;
                beginSyncedChunk(index);
                setVoiceActivityPhase(index === 0 ? "preparing" : "playing");
                upsertAgentStep({
                  id: "voice",
                  label: index === 0 ? "Preparing voice reply" : "Speaking",
                  status: "active",
                });
              },
              onTtsChunk: (data) => {
                if (usedSyncedChunks) {
                  appendSyncedChunkAudio(data);
                  setVoiceActivityPhase("playing");
                } else {
                  appendStreamingTtsChunk(data);
                }
              },
              onTtsChunkEnd: (index) => {
                endSyncedChunk(index);
                lastTtsOkIndex = index;
                setVoiceActivityPhase("playing");
                upsertAgentStep({
                  id: "voice",
                  label: "Speaking",
                  status: "active",
                });
              },
              onTtsStreamUsed: () => {
                usedWsTts = true;
              },
              onTtsBegin: () => {
                if (usedSyncedChunks) return;
                usedWsTts = true;
                setVoiceActivityPhase("preparing");
                upsertAgentStep({
                  id: "voice",
                  label: "Preparing voice reply",
                  status: "active",
                });
                beginStreamingTts();
              },
              onTtsEnd: () => {
                if (usedSyncedChunks) return;
                void endStreamingTts({
                  onStartPlay: () => {
                    setVoiceActivityPhase("playing");
                    upsertAgentStep({
                      id: "voice",
                      label: "Speaking",
                      status: "active",
                    });
                  },
                }).finally(clearAgentTurn);
              },
              onTtsError: () => {
                // Keep already-queued Urdu chunks playing; do not cancel into English TTS.
                wsTtsFailed = true;
              },
            });
          } catch {
            res = await api.sendChat(chatPayload);
          }
        } else {
          res = await api.sendChat(chatPayload);
        }

        // onReply may already have applied the full bubble; keep cart/meta in sync.
        applyChatResponse(res);
        setChatLoading(false);
        if (usedSyncedChunks && !wsTtsFailed) {
          void waitSyncedChunkPlayback().finally(clearAgentTurn);
        } else if (usedSyncedChunks && wsTtsFailed) {
          void waitSyncedChunkPlayback().finally(() => {
            // Only full HTTP Urdu fallback if nothing played yet (avoids Urdu→English flip).
            if (lastTtsOkIndex < 0) {
              runVoiceReply(res.reply_text, true);
            } else {
              clearAgentTurn();
            }
          });
        } else if (channel === "voice" && !usedWsTts) {
          runVoiceReply(res.reply_text, true);
        } else {
          clearAgentTurn();
        }
        return;
      } catch (err) {
        setChatError(
          err instanceof Error
            ? err.message
            : "Could not reach Dastarkhwan AI. Please try again."
        );
        clearAgentTurn();
        return;
      } finally {
        chatInFlight.current = false;
        setChatLoading(false);
      }
    },
    [sessionId, upsertAgentStep, handoffActive]
  );

  const confirmCurrentOrder = useCallback(async () => {
    if (!sessionId || sessionId !== currentSession.current || handoffActive ||
        chatInFlight.current || confirmInFlight.current) return null;
    confirmInFlight.current = true;
    setConfirmLoading(true);
    setConfirmError(null);

    try {
      const effectiveScheduled =
        scheduledFor ||
        (scheduledPickerValue
          ? new Date(scheduledPickerValue).toISOString()
          : null);

      const res = await api.confirmOrder({
        session_id: sessionId,
        scheduled_for: effectiveScheduled,
        order_type: effectiveScheduled ? "pickup" : "immediate",
      });

      if (!api.isTrackableOrderId(res.order_id) || res.status === "rejected") {
        throw new Error(
          "Order could not be confirmed. Please check your cart and try again."
        );
      }

      const newOrder: TrackedOrder = {
        order_id: res.order_id,
        status: res.status,
        eta_minutes: res.eta_minutes ?? etaMinutes,
        scheduled_for: res.scheduled_for ?? effectiveScheduled,
        pickup_code: res.pickup_code ?? pickupCode ?? null,
        order_type:
          res.order_type || (effectiveScheduled ? "pickup" : "immediate"),
        created_at: new Date().toISOString(),
      };

      setTrackedOrders((prev) => [
        newOrder,
        ...prev.filter((o) => o.order_id !== res.order_id),
      ]);

      setNeedsConfirmation(false);
      setCart(EMPTY_CART);
      setScheduledFor(null);
      setScheduledPickerValue("");
      setPickupCode(null);
      setCartOpen(false);

      const confirmText = newOrder.scheduled_for
        ? `Order ${res.order_id} confirmed for pickup at ${new Date(
            newOrder.scheduled_for
          ).toLocaleString()}${
            newOrder.pickup_code ? ` (Pickup Code: ${newOrder.pickup_code})` : ""
          }.`
        : `Order ${res.order_id} confirmed! Status: ${res.status}${
            res.eta_minutes ? ` (~${res.eta_minutes} mins)` : ""
          }.`;

      setLastReplyText(confirmText);
      setLastReplySeq((n) => n + 1);
      setMessages((prev) => [
        ...prev,
        {
          id: `sys_${Date.now()}`,
          role: "system",
          text: confirmText,
          timestamp: new Date().toISOString(),
        },
      ]);

      return res;
    } catch (err) {
      setConfirmError(
        err instanceof Error ? err.message : "Could not confirm order."
      );
      return null;
    } finally {
      confirmInFlight.current = false;
      setConfirmLoading(false);
    }
  }, [sessionId, scheduledFor, scheduledPickerValue, etaMinutes, pickupCode, handoffActive]);

  const submitOrderFeedback = useCallback(
    async (
      orderId: string,
      rating: number,
      tags: string[],
      comment?: string
    ) => {
      await api.submitFeedback({
        order_id: orderId,
        rating,
        tags,
        ...(comment ? { comment } : {}),
      });
      updateTrackedOrder(orderId, { feedback_submitted: true });
    },
    [updateTrackedOrder]
  );

  const startOrderEdit = useCallback(
    async (orderId: string) => {
      const sid = sessionId || localStorage.getItem(STORAGE_KEYS.sessionId);
      if (!sid) return;
      const res = await api.beginOrderEdit(sid, orderId);
      setCart(res.cart);
      setNeedsConfirmation(Boolean(res.needs_confirmation));
      setEtaMinutes(res.eta_minutes ?? null);
      setMessages((prev) => [
        ...prev,
        {
          id: `sys_edit_${Date.now()}`,
          role: "system",
          text: `Editing order ${orderId}. Your cart has your current items — tell me what to change, then confirm.`,
          timestamp: new Date().toISOString(),
        },
      ]);
    },
    [sessionId]
  );

  const value = useMemo<CustomerContextValue>(
    () => ({
      sessionId,
      menu,
      menuLoading,
      menuError,
      refreshMenu,
      cart,
      messages,
      chatLoading,
      chatError,
      agentSteps,
      agentTurnStartedAt,
      voiceActivityPhase,
      lastReplyText,
      lastReplySeq,
      needsConfirmation,
      handoffActive,
      handoffReason,
      etaMinutes,
      scheduledFor,
      pickupCode,
      recoveredSession,
      dismissRecoveredBanner,
      startFreshSession,
      people,
      activePerson,
      setActivePerson,
      addPerson,
      scheduledPickerValue,
      setScheduledPickerValue,
      clearScheduledPicker,
      cartOpen,
      setCartOpen,
      sendChatMessage,
      confirmCurrentOrder,
      startOrderEdit,
      confirmLoading,
      confirmError,
      trackedOrders,
      updateTrackedOrder,
      submitOrderFeedback,
    }),
    [
      sessionId,
      menu,
      menuLoading,
      menuError,
      refreshMenu,
      cart,
      messages,
      chatLoading,
      chatError,
      agentSteps,
      agentTurnStartedAt,
      voiceActivityPhase,
      lastReplyText,
      lastReplySeq,
      needsConfirmation,
      handoffActive,
      handoffReason,
      etaMinutes,
      scheduledFor,
      pickupCode,
      recoveredSession,
      dismissRecoveredBanner,
      startFreshSession,
      people,
      activePerson,
      addPerson,
      scheduledPickerValue,
      clearScheduledPicker,
      cartOpen,
      sendChatMessage,
      confirmCurrentOrder,
      startOrderEdit,
      confirmLoading,
      confirmError,
      trackedOrders,
      updateTrackedOrder,
      submitOrderFeedback,
    ]
  );

  return (
    <CustomerContext.Provider value={value}>
      {children}
    </CustomerContext.Provider>
  );
}

export function useCustomer() {
  const ctx = useContext(CustomerContext);
  if (!ctx) {
    throw new Error("useCustomer must be used inside CustomerProvider");
  }
  return ctx;
}

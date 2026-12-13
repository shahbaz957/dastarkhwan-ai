"use client";

import { useCallback, useEffect, useState } from "react";
import {
  AliasSuggestion,
  executeAdminAgentAction,
  getAgentTraces,
  getAliasSuggestions,
  TraceRecord,
} from "@/lib/admin-api";
import {
  EmptyState,
  ErrorState,
  LoadingState,
  PageHeader,
  StatusBadge,
} from "../_components/AdminUI";

export default function AgentTracesPage() {
  const [traces, setTraces] = useState<TraceRecord[]>([]);
  const [suggestions, setSuggestions] = useState<AliasSuggestion[]>([]);
  const [filter, setFilter] = useState<"all" | "failed" | "passed">("all");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [busyAlias, setBusyAlias] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const load = useCallback(async () => {
    setError(null);
    try {
      const [traceRes, aliasRes] = await Promise.all([
        getAgentTraces(
          filter === "all" ? undefined : { passed: filter === "passed" }
        ),
        getAliasSuggestions(),
      ]);
      setTraces(traceRes.traces);
      setSuggestions(aliasRes.suggestions);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load traces");
    } finally {
      setLoading(false);
    }
  }, [filter]);

  useEffect(() => {
    load();
  }, [load]);

  async function applyAlias(s: AliasSuggestion) {
    const key = `${s.item_id}_${s.suggested_alias}`;
    setBusyAlias(key);
    setNotice(null);
    try {
      await executeAdminAgentAction("add_alias", s);
      setNotice(`Added alias "${s.suggested_alias}" to ${s.item_name}.`);
      setSuggestions((prev) =>
        prev.filter(
          (x) => !(x.item_id === s.item_id && x.suggested_alias === s.suggested_alias)
        )
      );
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to add alias");
    } finally {
      setBusyAlias(null);
    }
  }

  if (loading) return <LoadingState label="Loading agent traces..." />;
  if (error) return <ErrorState message={error} onRetry={load} />;

  return (
    <div className="space-y-6">
      <PageHeader
        title="Agent Traces & Evaluations"
        subtitle="Inspect customer AI conversations, failures, and self-healing alias suggestions"
        action={
          <select
            value={filter}
            onChange={(e) => setFilter(e.target.value as "all" | "failed" | "passed")}
            className="rounded-md border border-admin-border bg-admin-surface px-4 py-2 text-base"
          >
            <option value="all">All Traces</option>
            <option value="failed">Failed Only</option>
            <option value="passed">Passed Only</option>
          </select>
        }
      />

      {notice && (
        <div className="rounded-md border border-admin-success-border bg-admin-success-bg px-4 py-3 text-sm font-semibold text-admin-success-text">
          {notice}
        </div>
      )}

      {suggestions.length > 0 && (
        <section className="admin-card p-5 space-y-3">
          <h3 className="text-lg font-bold text-admin-text">
            Self-Healing Alias Suggestions
          </h3>
          <div className="space-y-2">
            {suggestions.map((s) => {
              const key = `${s.item_id}_${s.suggested_alias}`;
              return (
                <div
                  key={key}
                  className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 rounded-md border border-admin-warn-border bg-admin-warn-bg p-3"
                >
                  <div>
                    <p className="font-semibold text-admin-warn-text">
                      Add &ldquo;{s.suggested_alias}&rdquo; → {s.item_name}
                    </p>
                    <p className="text-xs text-admin-warn-text">
                      From trace #{s.trace_id}: &ldquo;{s.source_message}&rdquo;
                    </p>
                  </div>
                  <button
                    type="button"
                    onClick={() => applyAlias(s)}
                    disabled={busyAlias === key}
                    className="admin-btn-primary text-sm py-1.5 px-3"
                  >
                    {busyAlias === key ? "Saving..." : "Approve Alias"}
                  </button>
                </div>
              );
            })}
          </div>
        </section>
      )}

      {traces.length === 0 ? (
        <EmptyState
          title="No traces found"
          description="Conversation evaluations will appear here as customers chat with the AI."
        />
      ) : (
        <div className="space-y-3">
          {traces.map((t) => (
            <article key={t.id} className="admin-card p-5 space-y-2">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <span className="font-bold text-admin-text">Trace #{t.id}</span>
                  <span className="text-sm text-admin-text-muted">
                    Session: {t.session_id}
                  </span>
                </div>
                <div className="flex items-center gap-2">
                  {t.evaluation?.failure_category && (
                    <StatusBadge
                      label={String(t.evaluation.failure_category)}
                      tone="warn"
                    />
                  )}
                  <StatusBadge
                    label={t.passed ? "Passed" : "Failed"}
                    tone={t.passed ? "success" : "danger"}
                  />
                </div>
              </div>
              <p className="text-sm text-admin-text">
                <strong>User:</strong> {t.user_message || "—"}
              </p>
              <p className="text-sm text-admin-text-muted">
                <strong>AI:</strong> {t.agent_reply || "—"}
              </p>
            </article>
          ))}
        </div>
      )}
    </div>
  );
}

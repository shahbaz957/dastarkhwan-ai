"use client";

import { useState } from "react";
import { useCustomer } from "@/context/CustomerContext";
import { Button, Card, Input } from "@/components/ui";
import { cn } from "@/lib/cn";

const CATEGORIES = [
  { id: "wrong_item", label: "Wrong item" },
  { id: "late", label: "Late" },
  { id: "quality", label: "Quality" },
  { id: "other", label: "Other" },
];

export function FeedbackForm({
  orderId,
  alreadySubmitted,
}: {
  orderId: string;
  alreadySubmitted?: boolean;
}) {
  const { submitOrderFeedback } = useCustomer();
  const [rating, setRating] = useState(5);
  const [tags, setTags] = useState<string[]>([]);
  const [comment, setComment] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [submitted, setSubmitted] = useState(Boolean(alreadySubmitted));

  const toggleTag = (id: string) =>
    setTags((prev) =>
      prev.includes(id) ? prev.filter((t) => t !== id) : [...prev, id]
    );

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setSubmitting(true);
    setError(null);
    try {
      await submitOrderFeedback(orderId, rating, tags, comment.trim());
      setSubmitted(true);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not submit feedback.");
    } finally {
      setSubmitting(false);
    }
  };

  if (submitted) {
    return (
      <div className="rounded-md border border-emerald-brand/30 bg-success-soft px-3.5 py-2.5 text-xs font-medium text-emerald-brand">
        Shukriya! Feedback ({rating}/5) recorded for {orderId}.
      </div>
    );
  }

  return (
    <Card variant="soft" padding="sm" className="space-y-3">
      <form onSubmit={handleSubmit} className="space-y-3">
        <p className="text-sm font-bold text-ink">
          Order kaisa raha? Rate 1–5
        </p>
        <div className="flex gap-1.5">
          {[1, 2, 3, 4, 5].map((star) => (
            <button
              key={star}
              type="button"
              onClick={() => setRating(star)}
              className={cn(
                "h-9 w-9 rounded-md border text-sm font-bold",
                star <= rating
                  ? "border-terracotta bg-terracotta text-white"
                  : "border-border-warm bg-surface text-ink-muted"
              )}
            >
              {star}
            </button>
          ))}
        </div>
        <div className="flex flex-wrap gap-1.5">
          {CATEGORIES.map((c) => (
            <button
              key={c.id}
              type="button"
              onClick={() => toggleTag(c.id)}
              className={cn(
                "rounded-md border px-3 py-1 text-xs font-medium",
                tags.includes(c.id)
                  ? "border-danger bg-danger-soft text-danger"
                  : "border-border-warm bg-surface text-ink-muted"
              )}
            >
              {c.label}
            </button>
          ))}
        </div>
        <Input
          type="text"
          value={comment}
          onChange={(e) => setComment(e.target.value)}
          placeholder="Optional comment..."
          className="text-xs"
        />
        {error && <p className="text-xs text-danger">{error}</p>}
        <Button type="submit" disabled={submitting} size="sm" pill={false}>
          {submitting ? "Submitting..." : "Submit Feedback"}
        </Button>
      </form>
    </Card>
  );
}
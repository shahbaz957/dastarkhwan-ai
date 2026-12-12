"use client";

import { useState } from "react";
import { useCustomer } from "@/context/CustomerContext";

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
      <div className="rounded-xl border border-emerald-200 bg-emerald-50 px-3.5 py-2.5 text-xs font-medium text-emerald-900">
        Shukriya! Feedback ({rating}/5) recorded for {orderId}.
      </div>
    );
  }

  return (
    <form
      onSubmit={handleSubmit}
      className="space-y-3 rounded-xl border border-zinc-200 bg-zinc-50 p-4"
    >
      <div>
        <p className="text-sm font-bold text-zinc-900">
          Order kaisa raha? Rate 1–5
        </p>
      </div>
      <div className="flex gap-1.5">
        {[1, 2, 3, 4, 5].map((star) => (
          <button
            key={star}
            type="button"
            onClick={() => setRating(star)}
            className={`h-9 w-9 rounded-lg border text-sm font-bold ${
              star <= rating
                ? "border-amber-500 bg-amber-500 text-white"
                : "border-zinc-300 bg-white text-zinc-600"
            }`}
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
            className={`rounded-full border px-3 py-1 text-xs font-medium ${
              tags.includes(c.id)
                ? "border-red-500 bg-red-50 text-red-800"
                : "border-zinc-300 bg-white text-zinc-700"
            }`}
          >
            {c.label}
          </button>
        ))}
      </div>
      <input
        type="text"
        value={comment}
        onChange={(e) => setComment(e.target.value)}
        placeholder="Optional comment..."
        className="w-full rounded-lg border border-zinc-300 bg-white px-3 py-2 text-xs text-zinc-900"
      />
      {error && <p className="text-xs text-red-600">{error}</p>}
      <button
        type="submit"
        disabled={submitting}
        className="rounded-xl bg-amber-600 px-4 py-2 text-xs font-semibold text-white hover:bg-amber-700 disabled:opacity-50"
      >
        {submitting ? "Submitting..." : "Submit Feedback"}
      </button>
    </form>
  );
}
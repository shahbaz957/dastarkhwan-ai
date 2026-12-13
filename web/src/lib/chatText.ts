/** Arabic script ranges used for Urdu/Arabic/Persian. */
const ARABIC_SCRIPT_RE =
  /[\u0600-\u06FF\u0750-\u077F\u08A0-\u08FF\uFB50-\uFDFF\uFE70-\uFEFF]/;

const LATIN_RE = /[A-Za-z]/;

export type TextDirection = "ltr" | "rtl" | "auto";

export function resolveTextDirection(text: string): TextDirection {
  const t = text.trim();
  if (!t) return "auto";
  const hasArabic = ARABIC_SCRIPT_RE.test(t);
  const hasLatin = LATIN_RE.test(t);
  if (hasArabic && !hasLatin) return "rtl";
  if (hasLatin && !hasArabic) return "ltr";
  return "auto";
}

/**
 * Light cleanup so dense agent replies (sections glued with " - ") render as lists in Markdown.
 */
export function preprocessAssistantMarkdown(text: string): string {
  let t = text.trim();
  if (!t) return t;
  // "**Main Dishes** - Chicken …" → header + bullet list
  t = t.replace(/\*\*([^*]+)\*\*\s*-\s+/g, "**$1**\n\n- ");
  return t;
}
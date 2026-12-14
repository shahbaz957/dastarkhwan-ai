"use client";

import React, { useMemo } from "react";
import ReactMarkdown, { type Components } from "react-markdown";
import remarkGfm from "remark-gfm";
import {
  preprocessAssistantMarkdown,
  resolveTextDirection,
} from "@/lib/chatText";

export type ChatMessageBodyProps = {
  text: string;
  role: "user" | "assistant" | "system";
  /** User bubble on terracotta — inverts markdown colors */
  tone?: "default" | "inverse";
  /** While tokens stream in, avoid partial Markdown glitches */
  streaming?: boolean;
  className?: string;
};

function useMarkdownComponents(inverse: boolean): Components {
  return useMemo(() => {
    const body = inverse ? "text-white/95" : "text-inherit";
    const muted = inverse ? "text-white/75" : "text-ink-muted";
    const link = inverse
      ? "text-white underline decoration-white/50 underline-offset-2"
      : "font-medium text-agent underline decoration-agent/40 underline-offset-2";

    const wrap = (
      Tag: "p" | "ul" | "ol" | "li" | "strong" | "em" | "h1" | "h2" | "h3" | "blockquote" | "th" | "td",
      className: string
    ) => {
      const Comp = ({ children }: { children?: React.ReactNode }) => (
        <Tag dir="auto" className={className}>
          {children}
        </Tag>
      );
      Comp.displayName = Tag;
      return Comp;
    };

    return {
      p: wrap("p", `mb-2 last:mb-0 leading-relaxed ${body}`),
      ul: wrap(
        "ul",
        `my-2 list-disc space-y-1 ps-5 marker:text-current ${body}`
      ),
      ol: wrap(
        "ol",
        `my-2 list-decimal space-y-1 ps-5 marker:text-current ${body}`
      ),
      li: wrap("li", `leading-relaxed ${body}`),
      strong: wrap("strong", `font-semibold ${body}`),
      em: wrap("em", `italic ${body}`),
      h1: wrap("h1", `mb-2 mt-3 text-base font-bold first:mt-0 ${body}`),
      h2: wrap("h2", `mb-2 mt-3 text-sm font-bold first:mt-0 ${body}`),
      h3: wrap("h3", `mb-1.5 mt-2 text-sm font-semibold first:mt-0 ${body}`),
      blockquote: wrap(
        "blockquote",
        `my-2 border-s-2 border-current/25 ps-3 italic opacity-90 ${body}`
      ),
      hr: () => (
        <hr
          className={
            inverse ? "my-3 border-white/25" : "my-3 border-border-warm"
          }
        />
      ),
      code: ({ className, children, ...rest }) => {
        const inline = !className;
        if (inline) {
          return (
            <code
              dir="auto"
              className={
                inverse
                  ? "rounded bg-black/20 px-1 py-0.5 font-mono text-[0.85em]"
                  : "rounded bg-canvas px-1 py-0.5 font-mono text-[0.85em] text-ink"
              }
              {...rest}
            >
              {children}
            </code>
          );
        }
        return (
          <code
            dir="auto"
            className={`block overflow-x-auto rounded-md p-3 font-mono text-xs leading-relaxed ${
              inverse ? "bg-black/25 text-white" : "bg-canvas text-ink"
            } ${className ?? ""}`}
            {...rest}
          >
            {children}
          </code>
        );
      },
      a: ({ href, children }) => (
        <a
          href={href}
          dir="auto"
          className={link}
          target="_blank"
          rel="noopener noreferrer"
        >
          {children}
        </a>
      ),
      table: ({ children }) => (
        <div dir="auto" className="my-2 max-w-full overflow-x-auto">
          <table className="w-full border-collapse text-left text-xs sm:text-sm">
            {children}
          </table>
        </div>
      ),
      th: wrap(
        "th",
        `border border-current/15 px-2 py-1.5 font-semibold ${
          inverse ? "bg-black/15" : "bg-surface-soft"
        }`
      ),
      td: wrap("td", `border border-current/15 px-2 py-1.5 align-top ${body}`),
      pre: ({ children }) => (
        <pre
          dir="auto"
          className={`my-2 overflow-x-auto rounded-md text-xs ${muted}`}
        >
          {children}
        </pre>
      ),
    };
  }, [inverse]);
}

export function ChatMessageBody({
  text,
  role,
  tone = "default",
  streaming = false,
  className = "",
}: ChatMessageBodyProps) {
  const inverse = tone === "inverse";
  const components = useMarkdownComponents(inverse);
  const dir = resolveTextDirection(text);

  const content =
    role === "assistant"
      ? preprocessAssistantMarkdown(text)
      : text.trim();

  const rootClass = [
    "chat-message-body text-sm leading-relaxed [text-align:start]",
    className,
  ]
    .filter(Boolean)
    .join(" ");

  if (role === "assistant" && !streaming && content) {
    return (
      <div
        className={rootClass}
        dir={dir}
        style={{ unicodeBidi: "plaintext" }}
      >
        <ReactMarkdown remarkPlugins={[remarkGfm]} components={components}>
          {content}
        </ReactMarkdown>
      </div>
    );
  }

  return (
    <p
      className={`${rootClass} whitespace-pre-wrap break-words`}
      dir={dir}
      style={{ unicodeBidi: "plaintext" }}
    >
      {content}
    </p>
  );
}
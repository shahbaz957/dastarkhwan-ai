import { cn } from "@/lib/cn";
import { Eyebrow, Muted, SectionTitle } from "./Typography";

export function SectionHeader({
  eyebrow,
  title,
  description,
  action,
  className,
}: {
  eyebrow?: string;
  title: string;
  description?: string;
  action?: React.ReactNode;
  className?: string;
}) {
  return (
    <div
      className={cn(
        "flex flex-wrap items-end justify-between gap-3",
        className
      )}
    >
      <div>
        {eyebrow && <Eyebrow>{eyebrow}</Eyebrow>}
        <SectionTitle className={eyebrow ? "mt-1" : undefined}>
          {title}
        </SectionTitle>
        {description && <Muted className="mt-1">{description}</Muted>}
      </div>
      {action}
    </div>
  );
}
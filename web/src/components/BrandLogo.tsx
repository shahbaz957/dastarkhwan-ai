import Image from "next/image";
import { cn } from "@/lib/cn";

export const DASTARKHWAN_ICON = "/dastarkhwan-icon.svg";
export const DASTARKHWAN_LOGO = "/dastarkhwan-logo.svg";

type BrandLogoProps = {
  /** `navbar` = icon + large readable type; `logo` = full SVG wordmark; `icon` = mark only */
  variant?: "logo" | "icon" | "navbar";
  className?: string;
  priority?: boolean;
};

/** Site wordmark (`dastarkhwan-logo.svg`) or app icon (`dastarkhwan-icon.svg`). */
export function BrandLogo({
  variant = "logo",
  className,
  priority = false,
}: BrandLogoProps) {
  if (variant === "navbar") {
    const iconSize = "h-11 w-11 sm:h-12 sm:w-12";
    return (
      <span
        className={cn("flex shrink-0 items-center gap-2.5 sm:gap-3", className)}
      >
        <Image
          src={DASTARKHWAN_ICON}
          alt=""
          width={52}
          height={52}
          priority={priority}
          className={cn("shrink-0 rounded-md", iconSize)}
        />
        {/* Same vertical size as icon; width grows with text (no truncate) */}
        <span
          className={cn(
            "flex w-auto flex-col justify-center gap-0.5",
            "h-11 sm:h-12"
          )}
        >
          <span className="whitespace-nowrap font-bold leading-none tracking-tight text-[#0E3B2E] text-[1.05rem] sm:text-[1.15rem]">
            Dastarkhwan
          </span>
          <span className="flex items-baseline gap-1.5 leading-none whitespace-nowrap">
            <span className="text-[10px] font-bold tracking-[0.22em] text-[#EA580C] sm:text-[11px]">
              AI
            </span>
            <span className="hidden text-[9px] font-medium text-stone-600 md:inline sm:text-[10px]">
              order in your language
            </span>
          </span>
        </span>
      </span>
    );
  }

  if (variant === "icon") {
    return (
      <Image
        src={DASTARKHWAN_ICON}
        alt=""
        width={48}
        height={48}
        priority={priority}
        className={cn("h-11 w-11 shrink-0 rounded-md sm:h-12 sm:w-12", className)}
      />
    );
  }

  return (
    <Image
      src={DASTARKHWAN_LOGO}
      alt="Dastarkhwan AI"
      width={360}
      height={120}
      priority={priority}
      className={cn(
        "h-14 w-auto max-w-[min(360px,85vw)] shrink-0 object-contain object-left sm:h-16 md:h-[4.25rem]",
        className
      )}
    />
  );
}
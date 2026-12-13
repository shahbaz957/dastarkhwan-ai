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
    return (
      <span
        className={cn("flex min-w-0 items-center gap-2.5 sm:gap-3", className)}
      >
        <Image
          src={DASTARKHWAN_ICON}
          alt=""
          width={52}
          height={52}
          priority={priority}
          className="h-11 w-11 shrink-0 rounded-md sm:h-12 sm:w-12"
        />
        <span className="min-w-0 leading-none">
          <span className="block font-bold tracking-tight text-[#0E3B2E] text-[1.35rem] sm:text-[1.55rem] md:text-[1.75rem]">
            Dastarkhwan
          </span>
          <span className="mt-1 flex flex-wrap items-baseline gap-x-2">
            <span className="text-sm font-bold tracking-[0.28em] text-[#EA580C] sm:text-base">
              AI
            </span>
            <span className="hidden text-[11px] font-medium text-stone-500 sm:inline sm:text-xs">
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
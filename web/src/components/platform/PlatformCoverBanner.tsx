"use client";

import Image from "next/image";

const COVER_SRC = "/images/grupo-quick-cover.png";

type PlatformCoverBannerProps = {
  /** Full-viewport hero (landing) or compact strip (platform home). */
  variant?: "hero" | "strip";
  children?: React.ReactNode;
};

export default function PlatformCoverBanner({
  variant = "strip",
  children,
}: PlatformCoverBannerProps) {
  const isHero = variant === "hero";

  return (
    <div
      className={
        isHero
          ? "absolute inset-0"
          : "relative mb-8 h-28 overflow-hidden rounded-2xl border border-white/10 sm:h-36"
      }
    >
      <Image
        src={COVER_SRC}
        alt="Quick"
        fill
        priority={isHero}
        className="object-cover object-center"
        sizes={isHero ? "100vw" : "(max-width: 768px) 100vw, 1024px"}
      />
      <div
        className={
          isHero
            ? "absolute inset-0 bg-gradient-to-b from-quick-black/75 via-quick-black/55 to-quick-black/92"
            : "absolute inset-0 bg-gradient-to-r from-quick-black/90 via-quick-black/50 to-quick-black/30"
        }
      />
      {isHero && (
        <div className="absolute inset-0 bg-grid-pattern bg-[size:64px_64px] opacity-20" />
      )}
      {children && (
        <div
          className={
            isHero
              ? "relative z-10"
              : "absolute inset-0 z-10 flex flex-col justify-center px-5 sm:px-8"
          }
        >
          {children}
        </div>
      )}
    </div>
  );
}

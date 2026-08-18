"use client";

import Image from "next/image";

const HERO_SRC = "/images/quick-us-hero.png";
const HERO_WIDTH = 1376;
const HERO_HEIGHT = 560;

type PlatformCoverBannerProps = {
  /** Compact hero logo (landing) or strip (platform home). */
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
          ? "relative mx-auto w-full max-w-3xl bg-black px-4"
          : "relative mb-8 h-28 overflow-hidden rounded-2xl bg-black sm:h-36"
      }
    >
      {isHero ? (
        <Image
          src={HERO_SRC}
          alt=""
          width={HERO_WIDTH}
          height={HERO_HEIGHT}
          priority
          className="h-auto w-full"
          sizes="(max-width: 768px) 100vw, 768px"
        />
      ) : (
        <Image
          src={HERO_SRC}
          alt=""
          fill
          className="object-contain object-center"
          sizes="(max-width: 768px) 100vw, 1024px"
        />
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

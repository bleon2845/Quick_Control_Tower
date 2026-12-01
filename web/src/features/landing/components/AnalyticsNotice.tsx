"use client";

import { useEffect, useRef, useState } from "react";
import { useTranslation } from "@/i18n/LanguageProvider";

const ACTION = "inline-flex h-11 w-full items-center justify-center rounded-[10px] border border-grafito-line2 bg-grafito-ink3 px-4 text-sm font-semibold text-grafito-d1 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-cabina-y";

export function AnalyticsNotice({
  gpc,
  privacyUrl,
  onAccept,
  onDecline,
  onClose,
}: {
  gpc: boolean;
  privacyUrl: string;
  onAccept: () => void;
  onDecline: () => void;
  onClose: () => void;
}) {
  const { t } = useTranslation();
  const noticeRef = useRef<HTMLElement>(null);
  const [dock, setDock] = useState<"bottom" | "top">("bottom");

  useEffect(() => {
    const onFocus = (event: FocusEvent) => {
      const target = event.target;
      const notice = noticeRef.current;
      if (!(target instanceof HTMLElement) || !notice || notice.contains(target)) return;
      const banner = notice.getBoundingClientRect();
      const box = target.getBoundingClientRect();
      const overlaps = box.bottom > banner.top && box.top < banner.bottom && box.right > banner.left && box.left < banner.right;
      if (overlaps) setDock((current) => (current === "bottom" ? "top" : "bottom"));
    };
    document.addEventListener("focusin", onFocus);
    return () => document.removeEventListener("focusin", onFocus);
  }, []);

  return (
    <section
      ref={noticeRef}
      data-analytics-notice
      role="region"
      aria-label={t("landing.analytics.choices")}
      className={`fixed left-4 z-30 w-[calc(100%-32px)] rounded-2xl border border-grafito-line bg-grafito-ink2 p-4 text-sm text-grafito-d1 shadow-pop min-[561px]:max-w-md ${dock === "bottom" ? "bottom-4" : "top-24"}`}
    >
      {gpc ? (
        <>
          <p>{t("landing.analytics.gpc")}</p>
          <button type="button" onClick={onClose} className={`${ACTION} mt-3`}>
            {t("landing.analytics.close")}
          </button>
        </>
      ) : (
        <>
          <p>
            {t("landing.analytics.body")}{" "}
            <a href={privacyUrl} className="underline underline-offset-2 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-cabina-y">
              {t("landing.analytics.privacy")}
            </a>
          </p>
          <div className="mt-3 grid grid-cols-2 gap-2">
            <button type="button" onClick={onDecline} className={ACTION}>{t("landing.analytics.decline")}</button>
            <button type="button" onClick={onAccept} className={ACTION}>{t("landing.analytics.accept")}</button>
          </div>
        </>
      )}
    </section>
  );
}

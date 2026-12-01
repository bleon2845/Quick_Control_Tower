"use client";

import { useDeferredValue, useEffect, useRef, useState, type ReactNode } from "react";
import { useRouter } from "next/navigation";
import { useQuery } from "@tanstack/react-query";
import { AlertCircle, FileText, Loader2, Mail, Search } from "lucide-react";
import { useAuth } from "@/context/AuthContext";
import { useTranslation } from "@/i18n/LanguageProvider";
import {
  apiGetImportDocumentsAsns,
  apiGetImportDocumentsMails,
  apiGetImportDocumentsSummary,
} from "@/lib/api";
import { formatLastSyncDateTime } from "@/lib/formatLastSync";
import { PageHeader } from "@/shared/ui/page-header";
import { StatusBadge as CabinaStatusBadge } from "@/shared/ui/status-badge";
import type {
  ImportAsn,
  ImportAsnStatus,
  ImportMail,
  ImportMailStatus,
} from "@/types/import-documents";

const REFRESH_MS = 60_000;
const PERIODS = [7, 30, 90] as const;

type T = (key: string) => string;

function formatNumber(value: number, locale: string): string {
  return new Intl.NumberFormat(locale === "es" ? "es-CO" : "en-US").format(value);
}

function place(port: string | null, country: string | null, city: string | null): string {
  if (!port && !country) return "—";
  const name = port ?? city ?? "";
  const extra = city && city !== port ? ` (${city})` : "";
  return `${name}${extra}${country ? `, ${country}` : ""}`;
}

function statusTone(status: string): "pos" | "warn" | "neg" | "n" {
  if (status === "processed" || status === "accepted") return "pos";
  if (status === "needs_review") return "warn";
  if (status === "failed") return "neg";
  return "n";
}

function StatusBadge({ status, t }: { status: string; t: T }) {
  return <CabinaStatusBadge label={t(`importDocuments.status.${status}`) || status} tone={statusTone(status)} />;
}

export default function ImportDocumentsPage() {
  const { isAuthenticated, user, hasPermission } = useAuth();
  const { t, locale } = useTranslation();
  const router = useRouter();
  const canManage = hasPermission("users");

  const [days, setDays] = useState<number>(30);
  const [asnStatus, setAsnStatus] = useState<ImportAsnStatus | "">("");
  const [mailStatus, setMailStatus] = useState<ImportMailStatus | "">("");
  const [search, setSearch] = useState("");
  const deferredSearch = useDeferredValue(search);

  useEffect(() => {
    if (user && !canManage) router.replace("/platform");
  }, [user, canManage, router]);

  const enabled = Boolean(isAuthenticated && canManage);
  const summaryQuery = useQuery({
    queryKey: ["import-documents-summary", days],
    queryFn: () => apiGetImportDocumentsSummary(days),
    enabled,
    refetchInterval: REFRESH_MS,
  });
  const asnsQuery = useQuery({
    queryKey: ["import-documents-asns", days, asnStatus, deferredSearch],
    queryFn: () => apiGetImportDocumentsAsns(days, asnStatus || null, deferredSearch),
    enabled,
    refetchInterval: REFRESH_MS,
  });
  const mailsQuery = useQuery({
    queryKey: ["import-documents-mails", days, mailStatus],
    queryFn: () => apiGetImportDocumentsMails(days, mailStatus || null),
    enabled,
    refetchInterval: REFRESH_MS,
  });

  if (!user || !canManage) {
    return (
      <div className="flex min-h-[40vh] items-center justify-center">
        <Loader2 className="h-8 w-8 animate-spin text-cabina-y-ink" />
      </div>
    );
  }

  const summary = summaryQuery.data;
  const asns = asnsQuery.data?.asns ?? [];
  const mails = mailsQuery.data?.mails ?? [];
  const loadError = summaryQuery.error ?? asnsQuery.error ?? mailsQuery.error;
  const lastRun = summary?.lastRun ?? null;
  const failedSteps = Object.entries(summary?.failedSteps ?? {}).sort((a, b) => b[1] - a[1]);

  const cards: { label: string; value: string; tone?: string }[] = summary
    ? [
        { label: t("importDocuments.cards.mails"), value: formatNumber(summary.mails.total, locale) },
        {
          label: t("importDocuments.cards.processed"),
          value: formatNumber(summary.mails.processed, locale),
          tone: "text-cabina-pos",
        },
        {
          label: t("importDocuments.cards.needsReview"),
          value: formatNumber(summary.mails.needs_review, locale),
          tone: "text-cabina-warn",
        },
        {
          label: t("importDocuments.cards.failed"),
          value: formatNumber(summary.mails.failed, locale),
          tone: "text-cabina-neg",
        },
        {
          label: t("importDocuments.cards.successRate"),
          value: summary.successRate == null ? "—" : `${Math.round(summary.successRate * 100)}%`,
        },
        {
          label: t("importDocuments.cards.asnsAccepted"),
          value: `${formatNumber(summary.asns.accepted, locale)} / ${formatNumber(summary.asns.total, locale)}`,
        },
        {
          label: t("importDocuments.cards.tokens"),
          value: `${formatNumber(summary.inputTokens, locale)} / ${formatNumber(summary.outputTokens, locale)}`,
        },
        {
          label: t("importDocuments.cards.cost"),
          value: summary.estimatedCostUsd == null ? "—" : `US$ ${summary.estimatedCostUsd.toFixed(4)}`,
        },
      ]
    : [];

  return (
    <div data-theme="cabina" className="-m-3 min-h-full space-y-6 bg-cabina-bg p-4 font-plex text-cabina-t1 sm:-m-5 sm:p-5 lg:-m-6 lg:p-6">
      <PageHeader
        title={t("sidebar.statusAutomations")}
        subtitle={t("importDocuments.subtitle")}
        actions={
        <label className="flex items-center gap-2 text-xs text-cabina-t2">
          {t("importDocuments.period")}
          <select
            value={days}
            onChange={(event) => setDays(Number(event.target.value))}
            className="h-8 rounded-lg border border-cabina-b2 bg-cabina-s1 px-2 text-[13px] text-cabina-t1"
          >
            {PERIODS.map((value) => (
              <option key={value} value={value}>
                {t("importDocuments.days").replace("{n}", String(value))}
              </option>
            ))}
          </select>
        </label>
        }
      />

      {loadError ? (
        <div className="flex items-start gap-3 rounded-xl border border-cabina-neg/30 bg-cabina-neg/10 px-4 py-3 text-sm text-cabina-neg">
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
          <span>{loadError instanceof Error ? loadError.message : t("importDocuments.loadError")}</span>
        </div>
      ) : null}

      {summaryQuery.isLoading ? (
        <div className="flex items-center justify-center py-16">
          <Loader2 className="h-8 w-8 animate-spin text-cabina-y-ink" />
        </div>
      ) : summary ? (
        <div className="space-y-6">
          <div className="overflow-x-auto">
          <ul className="grid w-max min-w-full grid-flow-col auto-cols-[minmax(12rem,1fr)] gap-3">
            {cards.map((card) => (
              <li key={card.label} className="rounded-xl border border-cabina-b1 bg-cabina-s1 px-4 py-3">
                <p className="text-xs text-cabina-t2">{card.label}</p>
                <p className={`mt-1 text-xl font-semibold tabular-nums ${card.tone ?? "text-cabina-t1"}`}>
                  {card.value}
                </p>
              </li>
            ))}
          </ul>
          </div>

          <div className="grid gap-3 md:grid-cols-2">
            <div className="rounded-xl border border-cabina-b1 bg-cabina-s1 px-4 py-3">
              <p className="text-xs text-cabina-t2">{t("importDocuments.cards.lastRun")}</p>
              {lastRun ? (
                <div className="mt-1 flex flex-wrap items-center gap-2 text-sm text-cabina-t1">
                  <span>{formatLastSyncDateTime(lastRun.finishedAt ?? lastRun.startedAt, locale)}</span>
                  <CabinaStatusBadge
                    label={t(`importDocuments.runStatus.${lastRun.status}`) || lastRun.status}
                    tone={lastRun.status === "processed" ? "pos" : "neg"}
                  />
                  <span className="text-xs text-cabina-t2">
                    {lastRun.found} · {lastRun.processed} ✓ · {lastRun.needsReview} ⚠ · {lastRun.failed} ✕
                  </span>
                  {lastRun.errorMessage ? (
                    <span className="w-full text-xs text-cabina-neg">{lastRun.errorMessage}</span>
                  ) : null}
                </div>
              ) : (
                <p className="mt-1 text-sm text-cabina-t2">{t("importDocuments.cards.neverRun")}</p>
              )}
            </div>
            <div className="rounded-xl border border-cabina-b1 bg-cabina-s1 px-4 py-3">
              <p className="text-xs text-cabina-t2">{t("importDocuments.failedStepsTitle")}</p>
              {failedSteps.length === 0 ? (
                <p className="mt-1 text-sm text-cabina-t2">—</p>
              ) : (
                <ul className="mt-1 flex flex-wrap gap-2">
                  {failedSteps.map(([step, total]) => (
                    <li
                      key={step}
                      className="rounded-full bg-cabina-neg/10 px-3 py-1 text-xs font-medium text-cabina-neg"
                    >
                      {t(`importDocuments.steps.${step}`) || step}: {total}
                    </li>
                  ))}
                </ul>
              )}
            </div>
          </div>
        </div>
      ) : null}

      <section className="mt-6 space-y-3">
        <div className="rounded-xl border border-cabina-b1 bg-cabina-s1 overflow-hidden">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-cabina-b1 px-5 py-4">
          <div className="flex items-center gap-2">
            <FileText className="h-5 w-5 text-cabina-y-ink" />
            <div>
              <h2 className="font-plex text-[20px] font-normal text-cabina-t1">{t("importDocuments.asnsTitle")}</h2>
              <p className="text-xs text-cabina-t2">{t("importDocuments.asnsHint")}</p>
            </div>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <label className="relative">
              <Search className="pointer-events-none absolute left-2 top-1/2 h-4 w-4 -translate-y-1/2 text-cabina-t2" />
              <input
                value={search}
                onChange={(event) => setSearch(event.target.value)}
                placeholder={t("importDocuments.search")}
                aria-label={t("importDocuments.search")}
                className="w-48 rounded-lg border border-cabina-b1 bg-cabina-s1 py-1 pl-8 pr-2 text-sm text-cabina-t1"
              />
            </label>
            <select
              value={asnStatus}
              onChange={(event) => setAsnStatus(event.target.value as ImportAsnStatus | "")}
              aria-label={t("importDocuments.columns.status")}
              className="rounded-lg border border-cabina-b1 bg-cabina-s1 px-2 py-1 text-sm text-cabina-t1"
            >
              <option value="">{t("importDocuments.all")}</option>
              <option value="accepted">{t("importDocuments.status.accepted")}</option>
              <option value="needs_review">{t("importDocuments.status.needs_review")}</option>
            </select>
          </div>
        </div>
        {asnsQuery.isLoading ? (
          <div className="flex items-center justify-center py-12">
            <Loader2 className="h-6 w-6 animate-spin text-cabina-y-ink" />
          </div>
        ) : asns.length === 0 ? (
          <p className="px-5 py-10 text-center text-sm text-cabina-t2">{t("importDocuments.emptyAsns")}</p>
        ) : (
          <ResizableTable
            columns={[
              { label: t("importDocuments.columns.asn"), width: 110 },
              { label: t("importDocuments.columns.subject"), width: 280 },
              { label: t("importDocuments.columns.mailDate"), width: 160 },
              { label: t("importDocuments.columns.inMintsoft"), width: 140, title: t("importDocuments.columns.inMintsoftHint") },
              { label: t("importDocuments.columns.container"), width: 120 },
              { label: t("importDocuments.columns.origin"), width: 180 },
              { label: t("importDocuments.columns.destination"), width: 180 },
              { label: t("importDocuments.columns.packages"), width: 90, align: "right" },
              { label: t("importDocuments.columns.packageType"), width: 110 },
              { label: t("importDocuments.columns.status"), width: 180, title: t("importDocuments.columns.statusHint") },
              { label: t("importDocuments.columns.document"), width: 200 },
            ]}
            rows={asns.map((row) => (
              <AsnRow key={row.asnNumber} row={row} locale={locale} t={t} />
            ))}
          />
        )}
        </div>
      </section>

      <section className="mt-6 space-y-3">
        <div className="rounded-xl border border-cabina-b1 bg-cabina-s1 overflow-hidden">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-cabina-b1 px-5 py-4">
          <div className="flex items-center gap-2">
            <Mail className="h-5 w-5 text-cabina-y-ink" />
            <div>
              <h2 className="font-plex text-[20px] font-normal text-cabina-t1">{t("importDocuments.mailsTitle")}</h2>
              <p className="text-xs text-cabina-t2">{t("importDocuments.mailsHint")}</p>
            </div>
          </div>
          <select
            value={mailStatus}
            onChange={(event) => setMailStatus(event.target.value as ImportMailStatus | "")}
            aria-label={t("importDocuments.columns.status")}
            className="rounded-lg border border-cabina-b1 bg-cabina-s1 px-2 py-1 text-sm text-cabina-t1"
          >
            <option value="">{t("importDocuments.all")}</option>
            <option value="processed">{t("importDocuments.status.processed")}</option>
            <option value="needs_review">{t("importDocuments.status.needs_review")}</option>
            <option value="failed">{t("importDocuments.status.failed")}</option>
          </select>
        </div>
        {mailsQuery.isLoading ? (
          <div className="flex items-center justify-center py-12">
            <Loader2 className="h-6 w-6 animate-spin text-cabina-y-ink" />
          </div>
        ) : mails.length === 0 ? (
          <p className="px-5 py-10 text-center text-sm text-cabina-t2">{t("importDocuments.emptyMails")}</p>
        ) : (
          <ResizableTable
            columns={[
              { label: t("importDocuments.columns.received"), width: 160 },
              { label: t("importDocuments.columns.asn"), width: 140 },
              { label: t("importDocuments.columns.status"), width: 130 },
              { label: t("importDocuments.columns.step"), width: 180 },
              { label: t("importDocuments.columns.reason"), width: 240 },
              { label: t("importDocuments.columns.subject"), width: 320 },
              { label: t("importDocuments.columns.attempts"), width: 100 },
              { label: t("importDocuments.columns.tokens"), width: 110, align: "right" },
              { label: t("importDocuments.columns.cost"), width: 120, align: "right" },
            ]}
            rows={mails.map((mail) => (
              <MailRow key={mail.id} mail={mail} locale={locale} t={t} />
            ))}
          />
        )}
        </div>
      </section>
    </div>
  );
}

function ResizableTable({
  columns,
  rows,
}: {
  columns: { label: string; width: number; align?: "left" | "right"; title?: string }[];
  rows: ReactNode;
}) {
  const [widths, setWidths] = useState(columns.map((column) => column.width));
  const drag = useRef<{ index: number; startX: number; startWidth: number } | null>(null);

  useEffect(() => {
    const onMove = (event: MouseEvent) => {
      const current = drag.current;
      if (!current) return;
      const next = Math.max(72, current.startWidth + event.clientX - current.startX);
      setWidths((previous) => previous.map((width, index) => (index === current.index ? next : width)));
    };
    const onUp = () => {
      drag.current = null;
    };
    window.addEventListener("mousemove", onMove);
    window.addEventListener("mouseup", onUp);
    return () => {
      window.removeEventListener("mousemove", onMove);
      window.removeEventListener("mouseup", onUp);
    };
  }, []);

  const total = widths.reduce((sum, width) => sum + width, 0);

  return (
    <div className="overflow-x-auto">
      <table className="finance-cabina-table table-fixed text-left text-[0.75rem]" style={{ width: total }}>
        <colgroup>
          {widths.map((width, index) => (
            <col key={columns[index]?.label ?? index} style={{ width }} />
          ))}
        </colgroup>
        <thead>
          <tr>
            {columns.map((column, index) => (
              <th
                key={column.label}
                title={column.title}
                className={`relative whitespace-nowrap px-3 py-2 ${column.align === "right" ? "text-right" : "text-left"}`}
              >
                {column.label}
                <span
                  role="separator"
                  aria-orientation="vertical"
                  aria-label={column.label}
                  className="absolute right-0 top-0 h-full w-1.5 cursor-col-resize"
                  onMouseDown={(event) => {
                    event.preventDefault();
                    drag.current = {
                      index,
                      startX: event.clientX,
                      startWidth: event.currentTarget.parentElement?.getBoundingClientRect().width ?? widths[index],
                    };
                  }}
                />
              </th>
            ))}
          </tr>
        </thead>
        <tbody>{rows}</tbody>
      </table>
    </div>
  );
}

function cellText(value: string): string {
  return `overflow-hidden text-ellipsis whitespace-nowrap px-4 py-2.5 ${value}`;
}

function AsnRow({ row, locale, t }: { row: ImportAsn; locale: string; t: T }) {
  return (
    <tr className="border-b border-cabina-b1 last:border-0">
      <td className={cellText("font-semibold tabular-nums text-cabina-t1")}>{row.asnNumber}</td>
      <td className={cellText("text-xs text-cabina-t1")} title={row.mailSubject ?? undefined}>
        {row.mailSubject ?? "—"}
      </td>
      <td className={cellText("text-xs text-cabina-t2")}>
        {formatLastSyncDateTime(row.mailReceivedAt, locale) ?? "—"}
      </td>
      <td className={cellText("")}>
        {row.mintsoftAsnIds.length > 0 ? (
          <span className="text-cabina-pos">✓ {t("importDocuments.confirmed")}</span>
        ) : (
          <span className="text-cabina-warn">{t("importDocuments.notConfirmed")}</span>
        )}
      </td>
      <td className={cellText("text-cabina-t1")}>{row.containerSize ? `${row.containerSize}'` : "—"}</td>
      <td className={cellText("text-cabina-t1")} title={place(row.originPort, row.originCountry, row.originCity)}>
        {place(row.originPort, row.originCountry, row.originCity)}
      </td>
      <td
        className={cellText("text-cabina-t1")}
        title={place(row.destinationPort, row.destinationCountry, row.destinationCity)}
      >
        {place(row.destinationPort, row.destinationCountry, row.destinationCity)}
      </td>
      <td className={cellText("text-right tabular-nums text-cabina-t1")}>
        {row.packageCount != null ? formatNumber(row.packageCount, locale) : "—"}
      </td>
      <td className={cellText("text-cabina-t1")}>{row.packageType ?? "—"}</td>
      <td className="px-4 py-2.5">
        <StatusBadge status={row.reviewStatus} t={t} />
        {row.reviewReason ? <p className="mt-1 text-xs text-cabina-warn">{row.reviewReason}</p> : null}
      </td>
      <td className={cellText("text-xs text-cabina-t2")} title={row.documentName ?? undefined}>
        {row.documentName ?? "—"}
      </td>
    </tr>
  );
}

function MailRow({ mail, locale, t }: { mail: ImportMail; locale: string; t: T }) {
  return (
    <tr className="border-b border-cabina-b1 align-top last:border-0">
      <td className={cellText("text-xs text-cabina-t2")}>
        {formatLastSyncDateTime(mail.receivedAt, locale) ?? "—"}
      </td>
      <td className={cellText("tabular-nums text-cabina-t1")} title={mail.asnNumbers.join(", ")}>
        {mail.asnNumbers.join(", ") || "—"}
      </td>
      <td className="px-4 py-2.5">
        <StatusBadge status={mail.status} t={t} />
      </td>
      <td className={cellText("text-xs text-cabina-t1")}>
        {mail.failedStep ? t(`importDocuments.steps.${mail.failedStep}`) || mail.failedStep : "—"}
      </td>
      <td
        className={cellText(`text-xs ${mail.errorMessage ? "text-cabina-neg" : "text-cabina-t2"}`)}
        title={mail.errorMessage ?? undefined}
      >
        {mail.errorMessage ?? "—"}
      </td>
      <td className={cellText("text-xs text-cabina-t2")} title={mail.subject}>
        {mail.subject}
      </td>
      <td className={cellText("tabular-nums text-cabina-t1")}>{mail.attempts}</td>
      <td className={cellText("text-right tabular-nums text-xs text-cabina-t2")}>
        {formatNumber(mail.inputTokens + mail.outputTokens, locale)}
      </td>
      <td className={cellText("text-right tabular-nums text-xs text-cabina-t1")}>
        {mail.estimatedCostUsd == null ? "—" : `US$ ${mail.estimatedCostUsd.toFixed(4)}`}
      </td>
    </tr>
  );
}

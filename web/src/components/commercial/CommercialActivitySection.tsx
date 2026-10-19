"use client";

import { memo, useMemo, useState } from "react";
import { ChevronDown, ChevronUp, Table2 } from "lucide-react";
import { AgGridReact } from "ag-grid-react";
import {
  AllCommunityModule,
  ModuleRegistry,
  type ColDef,
  type ValueFormatterParams,
} from "ag-grid-community";
import FinanceMetricCard, { FinanceMetricCardRow } from "@/components/finance/FinanceMetricCard";
import TableCsvExportButton from "@/components/kpi/TableCsvExportButton";
import { SectionTitle } from "@/components/kpi/KpiCard";
import { formatNumber } from "@/lib/kpiFormat";
import { useTranslation } from "@/i18n/LanguageProvider";
import { LEDGER_COLORS } from "@/components/kpi/charts/theme";
import type {
  CommercialActivityByOwner,
  CommercialActivityPayload,
  CommercialActivityStaleAccount,
} from "@/types/commercial";

import "ag-grid-community/styles/ag-grid.css";
import "ag-grid-community/styles/ag-theme-alpine.css";
import "@/components/operational-overview/operational-overview-grid.css";

ModuleRegistry.registerModules([AllCommunityModule]);

const WHITE = LEDGER_COLORS.surface;
const YELLOW = LEDGER_COLORS.midBar;
const SILVER = "#A5A5A5";

type Props = {
  data?: CommercialActivityPayload | null;
};

function rankCellClass(rank: number | null | undefined): string | undefined {
  const n = Number(rank ?? 0);
  if (!Number.isFinite(n) || n <= 0) return undefined;
  if (n === 1) return "ops-grid-cell-priority-green";
  if (n === 2) return "ops-grid-cell-priority-yellow";
  if (n === 3) return "ops-grid-cell-priority-orange";
  return "ops-grid-cell-priority-red";
}

function formatActivityDate(iso: string | null | undefined): string {
  if (!iso) return "—";
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return "—";
  return d.toLocaleDateString("en-CA");
}

function ActivityOwnerTable({ rows }: { rows: CommercialActivityByOwner[] }) {
  const { t } = useTranslation();
  const [open, setOpen] = useState(false);

  const columnDefs = useMemo<ColDef<CommercialActivityByOwner>[]>(
    () => [
      {
        field: "rank",
        headerName: t("commercial.activity.columns.rank"),
        minWidth: 90,
        maxWidth: 110,
        type: "numericColumn",
        filter: "agNumberColumnFilter",
        valueFormatter: (p) => formatNumber(Number(p.value ?? 0)),
        cellClass: (p) => rankCellClass(p.value as number),
        sort: "asc",
      },
      {
        field: "ownerName",
        headerName: t("commercial.activity.columns.commercial"),
        flex: 1.2,
        minWidth: 140,
        filter: "agTextColumnFilter",
      },
      {
        field: "activityCount",
        headerName: t("commercial.activity.columns.activities"),
        minWidth: 110,
        type: "numericColumn",
        filter: "agNumberColumnFilter",
        valueFormatter: (p) => formatNumber(Number(p.value ?? 0)),
      },
      {
        field: "accountsTouched",
        headerName: t("commercial.activity.columns.accounts"),
        minWidth: 110,
        type: "numericColumn",
        filter: "agNumberColumnFilter",
        valueFormatter: (p) => formatNumber(Number(p.value ?? 0)),
      },
      {
        field: "emailCount",
        headerName: t("commercial.activity.columns.email"),
        minWidth: 90,
        type: "numericColumn",
        filter: "agNumberColumnFilter",
        valueFormatter: (p) => formatNumber(Number(p.value ?? 0)),
      },
      {
        field: "callCount",
        headerName: t("commercial.activity.columns.calls"),
        minWidth: 90,
        type: "numericColumn",
        filter: "agNumberColumnFilter",
        valueFormatter: (p) => formatNumber(Number(p.value ?? 0)),
      },
      {
        field: "eventCount",
        headerName: t("commercial.activity.columns.events"),
        minWidth: 90,
        type: "numericColumn",
        filter: "agNumberColumnFilter",
        valueFormatter: (p) => formatNumber(Number(p.value ?? 0)),
      },
      {
        field: "openFollowUps",
        headerName: t("commercial.activity.columns.openFollowUps"),
        minWidth: 120,
        type: "numericColumn",
        filter: "agNumberColumnFilter",
        valueFormatter: (p) => formatNumber(Number(p.value ?? 0)),
      },
    ],
    [t],
  );

  const defaultColDef = useMemo<ColDef>(
    () => ({ sortable: true, filter: true, resizable: true, flex: 1, minWidth: 90 }),
    [],
  );

  const exportColumns = useMemo(
    () => [
      t("commercial.activity.columns.rank"),
      t("commercial.activity.columns.commercial"),
      t("commercial.activity.columns.activities"),
      t("commercial.activity.columns.accounts"),
      t("commercial.activity.columns.email"),
      t("commercial.activity.columns.calls"),
      t("commercial.activity.columns.events"),
      t("commercial.activity.columns.openFollowUps"),
    ],
    [t],
  );

  const exportRows = useMemo(
    () =>
      rows.map((r) => ({
        [exportColumns[0]]: r.rank,
        [exportColumns[1]]: r.ownerName,
        [exportColumns[2]]: r.activityCount,
        [exportColumns[3]]: r.accountsTouched,
        [exportColumns[4]]: r.emailCount,
        [exportColumns[5]]: r.callCount,
        [exportColumns[6]]: r.eventCount,
        [exportColumns[7]]: r.openFollowUps,
      })),
    [exportColumns, rows],
  );

  if (!rows.length) return null;

  return (
    <div className="mb-4 overflow-hidden rounded-[6px] border border-ledger-rule bg-ledger-surface">
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-quick-yellow/15 px-4 py-3 sm:px-5">
        <div className="flex min-w-0 items-start gap-3">
          <span className="mt-0.5 flex h-9 w-9 shrink-0 items-center justify-center rounded-lg border border-quick-yellow/25 bg-quick-yellow/10">
            <Table2 className="h-4 w-4 text-quick-yellow" aria-hidden />
          </span>
          <div className="min-w-0">
            <h3 className="truncate font-display text-sm font-bold uppercase tracking-wide text-white sm:text-base">
              {t("commercial.activity.byOwnerTitle")}
            </h3>
            <p className="text-xs text-quick-gray-light">
              {rows.length.toLocaleString()} {t("commercial.tableRows")}
            </p>
          </div>
        </div>
        <div className="flex shrink-0 items-center gap-2">
          <TableCsvExportButton
            rows={exportRows}
            columns={exportColumns}
            totalRows={rows.length}
            downloadFilename="commercial-activity-by-owner.csv"
            className="inline-flex items-center gap-1.5 rounded-lg border border-quick-yellow/30 bg-quick-black/40 px-3 py-1.5 text-xs font-semibold text-quick-yellow transition hover:border-quick-yellow hover:bg-quick-yellow/10 disabled:cursor-not-allowed disabled:opacity-50"
          />
          <button
            type="button"
            onClick={() => setOpen((v) => !v)}
            className="inline-flex items-center gap-1.5 rounded-lg border border-white/10 bg-white/5 px-3 py-1.5 text-xs font-semibold text-white transition hover:border-quick-yellow/30 hover:bg-quick-yellow/10 hover:text-quick-yellow"
            aria-expanded={open}
          >
            {open ? (
              <>
                <ChevronUp className="h-4 w-4" aria-hidden />
                {t("commercial.hideTable")}
              </>
            ) : (
              <>
                <ChevronDown className="h-4 w-4" aria-hidden />
                {t("commercial.showTable")}
              </>
            )}
          </button>
        </div>
      </div>
      {open ? (
        <div className="ops-table-panel-body px-3 py-3 sm:px-4 sm:py-4">
          <div className="ops-overview-grid-scroll max-h-[420px] overflow-auto">
            <div className="ag-theme-alpine ops-overview-grid w-full">
              <AgGridReact<CommercialActivityByOwner>
                theme="legacy"
                rowData={rows}
                columnDefs={columnDefs}
                defaultColDef={defaultColDef}
                animateRows
                suppressCellFocus
                suppressDragLeaveHidesColumns
                domLayout="autoHeight"
                headerHeight={44}
                rowHeight={38}
                getRowId={(p) => p.data.ownerName}
                overlayNoRowsTemplate={`<span class="ops-grid-empty">${t("commercial.noTableData")}</span>`}
              />
            </div>
          </div>
        </div>
      ) : null}
    </div>
  );
}

function StaleAccountsTable({
  rows,
  staleDays,
}: {
  rows: CommercialActivityStaleAccount[];
  staleDays: number;
}) {
  const { t } = useTranslation();
  const [open, setOpen] = useState(false);

  const columnDefs = useMemo<ColDef<CommercialActivityStaleAccount>[]>(
    () => [
      {
        field: "accountName",
        headerName: t("commercial.activity.columns.account"),
        flex: 1.4,
        minWidth: 160,
        filter: "agTextColumnFilter",
      },
      {
        field: "ownerName",
        headerName: t("commercial.activity.columns.commercial"),
        flex: 1,
        minWidth: 130,
        filter: "agTextColumnFilter",
      },
      {
        field: "daysSinceLast",
        headerName: t("commercial.activity.columns.daysSince"),
        minWidth: 120,
        type: "numericColumn",
        filter: "agNumberColumnFilter",
        valueFormatter: (p: ValueFormatterParams<CommercialActivityStaleAccount>) =>
          p.value == null ? "—" : formatNumber(Number(p.value)),
        cellClass: (p) => {
          const n = Number(p.value ?? 0);
          if (n >= 30) return "ops-grid-cell-danger";
          if (n >= staleDays) return "ops-grid-cell-priority-yellow";
          return undefined;
        },
        sort: "desc",
      },
      {
        field: "lastActivity",
        headerName: t("commercial.activity.columns.lastActivity"),
        minWidth: 120,
        filter: "agTextColumnFilter",
        valueFormatter: (p) => formatActivityDate(p.value as string | null),
      },
      {
        field: "activityCount",
        headerName: t("commercial.activity.columns.activities"),
        minWidth: 110,
        type: "numericColumn",
        filter: "agNumberColumnFilter",
        valueFormatter: (p) => formatNumber(Number(p.value ?? 0)),
      },
      {
        field: "openFollowUps",
        headerName: t("commercial.activity.columns.openFollowUps"),
        minWidth: 120,
        type: "numericColumn",
        filter: "agNumberColumnFilter",
        valueFormatter: (p) => formatNumber(Number(p.value ?? 0)),
      },
    ],
    [staleDays, t],
  );

  const defaultColDef = useMemo<ColDef>(
    () => ({ sortable: true, filter: true, resizable: true, flex: 1, minWidth: 100 }),
    [],
  );

  const exportColumns = useMemo(
    () => [
      t("commercial.activity.columns.account"),
      t("commercial.activity.columns.commercial"),
      t("commercial.activity.columns.daysSince"),
      t("commercial.activity.columns.lastActivity"),
      t("commercial.activity.columns.activities"),
      t("commercial.activity.columns.openFollowUps"),
    ],
    [t],
  );

  const exportRows = useMemo(
    () =>
      rows.map((r) => ({
        [exportColumns[0]]: r.accountName,
        [exportColumns[1]]: r.ownerName,
        [exportColumns[2]]: r.daysSinceLast ?? "",
        [exportColumns[3]]: formatActivityDate(r.lastActivity),
        [exportColumns[4]]: r.activityCount,
        [exportColumns[5]]: r.openFollowUps,
      })),
    [exportColumns, rows],
  );

  if (!rows.length) return null;

  return (
    <div className="mb-6 overflow-hidden rounded-[6px] border border-ledger-rule bg-ledger-surface">
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-quick-yellow/15 px-4 py-3 sm:px-5">
        <div className="flex min-w-0 items-start gap-3">
          <span className="mt-0.5 flex h-9 w-9 shrink-0 items-center justify-center rounded-lg border border-quick-yellow/25 bg-quick-yellow/10">
            <Table2 className="h-4 w-4 text-quick-yellow" aria-hidden />
          </span>
          <div className="min-w-0">
            <h3 className="truncate font-display text-sm font-bold uppercase tracking-wide text-white sm:text-base">
              {t("commercial.activity.staleTitle")}
            </h3>
            <p className="text-xs text-quick-gray-light">
              {t("commercial.activity.staleSubtitle").replace("{days}", String(staleDays))} ·{" "}
              {rows.length.toLocaleString()} {t("commercial.tableRows")}
            </p>
          </div>
        </div>
        <div className="flex shrink-0 items-center gap-2">
          <TableCsvExportButton
            rows={exportRows}
            columns={exportColumns}
            totalRows={rows.length}
            downloadFilename="commercial-activity-stale-accounts.csv"
            className="inline-flex items-center gap-1.5 rounded-lg border border-quick-yellow/30 bg-quick-black/40 px-3 py-1.5 text-xs font-semibold text-quick-yellow transition hover:border-quick-yellow hover:bg-quick-yellow/10 disabled:cursor-not-allowed disabled:opacity-50"
          />
          <button
            type="button"
            onClick={() => setOpen((v) => !v)}
            className="inline-flex items-center gap-1.5 rounded-lg border border-white/10 bg-white/5 px-3 py-1.5 text-xs font-semibold text-white transition hover:border-quick-yellow/30 hover:bg-quick-yellow/10 hover:text-quick-yellow"
            aria-expanded={open}
          >
            {open ? (
              <>
                <ChevronUp className="h-4 w-4" aria-hidden />
                {t("commercial.hideTable")}
              </>
            ) : (
              <>
                <ChevronDown className="h-4 w-4" aria-hidden />
                {t("commercial.showTable")}
              </>
            )}
          </button>
        </div>
      </div>
      {open ? (
        <div className="ops-table-panel-body px-3 py-3 sm:px-4 sm:py-4">
          <div className="ops-overview-grid-scroll max-h-[420px] overflow-auto">
            <div className="ag-theme-alpine ops-overview-grid w-full">
              <AgGridReact<CommercialActivityStaleAccount>
                theme="legacy"
                rowData={rows}
                columnDefs={columnDefs}
                defaultColDef={defaultColDef}
                animateRows
                suppressCellFocus
                suppressDragLeaveHidesColumns
                domLayout="autoHeight"
                headerHeight={44}
                rowHeight={38}
                getRowId={(p) => p.data.accountName}
                overlayNoRowsTemplate={`<span class="ops-grid-empty">${t("commercial.noTableData")}</span>`}
              />
            </div>
          </div>
        </div>
      ) : null}
    </div>
  );
}

function CommercialActivitySectionInner({ data }: Props) {
  const { t } = useTranslation();
  const cards = data?.cards;
  const byOwner = data?.byOwner ?? [];
  const stale = data?.staleAccounts ?? [];
  const staleDays = data?.staleDays ?? 14;

  const hasSignal =
    (cards?.activityVolume ?? 0) > 0 || byOwner.length > 0 || stale.length > 0;
  if (!hasSignal) {
    return (
      <div className="mb-6">
        <SectionTitle>{t("commercial.activity.title")}</SectionTitle>
        <p className="text-sm text-quick-gray-light">{t("commercial.activity.empty")}</p>
      </div>
    );
  }

  const volume = cards?.activityVolume ?? 0;
  const accounts = cards?.accountsTouched ?? 0;
  const followUps = cards?.openFollowUps ?? 0;
  const staleCount = cards?.staleAccounts ?? 0;
  const email = cards?.emailCount ?? 0;
  const call = cards?.callCount ?? 0;
  const event = cards?.eventCount ?? 0;

  return (
    <div className="mb-6">
      <SectionTitle>{t("commercial.activity.title")}</SectionTitle>
      <p className="mb-3 text-xs text-ledger-ink-2">
        {t("commercial.activity.subtitle").replace("{days}", String(staleDays))}
      </p>

      <FinanceMetricCardRow>
        <FinanceMetricCard
          title={t("commercial.activity.volume")}
          value={formatNumber(volume)}
          accentColor={YELLOW}
          subtitle={`${formatNumber(email)} Email · ${formatNumber(call)} Call · ${formatNumber(event)} Event`}
        />
        <FinanceMetricCard
          title={t("commercial.activity.accountsTouched")}
          value={formatNumber(accounts)}
          accentColor={WHITE}
          subtitle={t("commercial.activity.accountsHint")}
        />
        <FinanceMetricCard
          title={t("commercial.activity.openFollowUps")}
          value={formatNumber(followUps)}
          accentColor={SILVER}
          subtitle={t("commercial.activity.followUpsHint")}
        />
        <FinanceMetricCard
          title={t("commercial.activity.staleCard")}
          value={formatNumber(staleCount)}
          accentColor={WHITE}
          subtitle={t("commercial.activity.staleCardHint").replace("{days}", String(staleDays))}
        />
      </FinanceMetricCardRow>

      <ActivityOwnerTable rows={byOwner} />
      <StaleAccountsTable rows={stale} staleDays={staleDays} />
    </div>
  );
}

const CommercialActivitySection = memo(CommercialActivitySectionInner);
export default CommercialActivitySection;

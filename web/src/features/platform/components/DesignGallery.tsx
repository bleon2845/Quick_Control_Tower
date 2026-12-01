"use client";

import { useState } from "react";
import { Box, Package } from "lucide-react";
import { useTranslation } from "@/i18n/LanguageProvider";
import { Button } from "@/shared/ui/button";
import { ChartCard, type ChartSeries } from "@/shared/ui/chart-card";
import { Chip } from "@/shared/ui/chip";
import { DetailPanel } from "@/shared/ui/detail-panel";
import { DynamicTable, type DynamicColumn, type DynamicView } from "@/shared/ui/dynamic-table";
import { Field, TextArea, TextField } from "@/shared/ui/field";
import { FixedTable } from "@/shared/ui/fixed-table";
import { KpiCard, KpiCardSkeleton } from "@/shared/ui/kpi-card";
import { Modal } from "@/shared/ui/modal";
import { PageHeader } from "@/shared/ui/page-header";
import { PanelCard } from "@/shared/ui/panel-card";
import { SectionTitle } from "@/shared/ui/section-title";
import { SegmentedControl } from "@/shared/ui/segmented-control";
import { StatusBadge } from "@/shared/ui/status-badge";
import { EmptyState, ErrorState } from "@/shared/ui/state-message";
import { Tabs } from "@/shared/ui/tabs";
import { Tile } from "@/shared/ui/tile";

const CATEGORIES = ["Mon", "Tue", "Wed", "Thu", "Fri"];
const SERIES: ChartSeries[] = [
  { name: "current", kind: "bar", role: "primary", data: [12, 18, 14, 22, 19] },
  { name: "compare", kind: "bar", role: "compare", data: [10, 11, 13, 12, 15] },
  { name: "trend", kind: "line", role: "trend", data: [9, 12, 13, 16, 18] },
];

type SampleRow = { id: string; customer: string; amount: number; open: boolean };

const ROWS: SampleRow[] = [
  { id: "SO-48211", customer: "Northline", amount: 1280, open: true },
  { id: "SO-48212", customer: "Harbor Co", amount: 640, open: false },
  { id: "SO-48213", customer: "Andes", amount: 2100, open: true },
];

export function DesignGallery() {
  const { t } = useTranslation();
  const [period, setPeriod] = useState("today");
  const [tab, setTab] = useState("open");
  const [chip, setChip] = useState("yes");
  const [tile, setTile] = useState("box");
  const [modal, setModal] = useState(false);
  const [detail, setDetail] = useState(false);
  const [selected, setSelected] = useState("SO-48211");
  const [chartState, setChartState] = useState<"ready" | "loading" | "empty" | "error">("ready");

  const columns: DynamicColumn<SampleRow>[] = [
    { id: "id", header: t("platformChrome.gallery.order"), mono: true, render: (row) => row.id, sortValue: (row) => row.id },
    { id: "customer", header: t("platformChrome.gallery.customer"), render: (row) => row.customer, sortValue: (row) => row.customer },
    { id: "amount", header: t("platformChrome.gallery.amount"), numeric: true, render: (row) => String(row.amount), sortValue: (row) => row.amount },
  ];
  const views: DynamicView<SampleRow>[] = [
    { id: "all", label: t("platformChrome.gallery.viewAll"), match: () => true },
    { id: "open", label: t("platformChrome.gallery.viewOpen"), match: (row) => row.open },
  ];

  return (
    <div data-theme="cabina" className="-m-3 min-h-full space-y-8 bg-cabina-bg p-4 font-plex text-cabina-t1 sm:-m-5 sm:p-5 lg:-m-6 lg:p-6">
      <PageHeader
        title={t("platformChrome.gallery.title")}
        subtitle={t("platformChrome.gallery.subtitle")}
        dataAsOfLabel={t("platformChrome.dataAsOf")}
        dataAsOf="08:00"
        actions={
          <>
            <SegmentedControl
              label={t("platformChrome.gallery.period")}
              value={period}
              onChange={setPeriod}
              options={[
                { id: "today", label: t("platformChrome.gallery.today") },
                { id: "month", label: t("platformChrome.gallery.month") },
                { id: "year", label: t("platformChrome.gallery.year") },
              ]}
            />
            <Button variant="secondary">{t("platformChrome.gallery.export")}</Button>
            <Button variant="primary">{t("platformChrome.gallery.continue")}</Button>
          </>
        }
      />

      <section className="space-y-3">
        <SectionTitle title={t("platformChrome.gallery.buttons")} count="5" />
        <div className="flex flex-wrap items-center gap-2">
          <Button variant="primary">{t("platformChrome.gallery.continue")}</Button>
          <Button variant="secondary">{t("platformChrome.gallery.export")}</Button>
          <Button variant="ghost">{t("platformChrome.closeMenu")}</Button>
          <Button variant="ink">{t("platformChrome.openDashboard")}</Button>
          <Button variant="danger">{t("platformChrome.gallery.close")}</Button>
          <Button variant="primary" busy>{t("platformChrome.gallery.save")}</Button>
          <Button variant="primary" disabled>{t("platformChrome.gallery.continue")}</Button>
          <Button variant="secondary" size="lg" icon={<Package className="h-[15px] w-[15px]" aria-hidden />}>{t("platformChrome.gallery.export")}</Button>
          <Button variant="secondary" icon={<Package className="h-[15px] w-[15px]" aria-hidden />} aria-label={t("platformChrome.gallery.export")} />
        </div>
      </section>

      <section className="grid gap-4 min-[861px]:grid-cols-2">
        <SectionTitle title={t("platformChrome.gallery.fields")} />
        <Field id="order" label={t("platformChrome.gallery.fieldLabel")} hint={t("platformChrome.gallery.fieldHint")}>
          <TextField id="order" defaultValue="SO-48211" />
        </Field>
        <Field id="required" label={t("platformChrome.gallery.fieldLabel")} error={t("platformChrome.gallery.fieldError")} required>
          <TextField id="required" error aria-invalid />
        </Field>
        <Field id="notes" label={t("platformChrome.gallery.sampleTitle")}>
          <TextArea id="notes" readOnly defaultValue={t("platformChrome.gallery.sampleSubtitle")} />
        </Field>
      </section>

      <section className="space-y-3">
        <SectionTitle title={t("platformChrome.gallery.selection")} />
        <Tabs
          label={t("platformChrome.gallery.selection")}
          value={tab}
          onChange={setTab}
          items={[
            { id: "open", label: t("platformChrome.gallery.viewOpen") },
            { id: "all", label: t("platformChrome.gallery.viewAll") },
          ]}
        />
        <div className="flex flex-wrap gap-2">
          <Chip label={t("platformChrome.gallery.chipYes")} selected={chip === "yes"} onClick={() => setChip("yes")} />
          <Chip label={t("platformChrome.gallery.chipNo")} selected={chip === "no"} onClick={() => setChip("no")} />
        </div>
        <div className="flex gap-2">
          <Tile label={t("platformChrome.gallery.tileBox")} selected={tile === "box"} onClick={() => setTile("box")} icon={<Box className="h-5 w-5" aria-hidden />} />
          <Tile label={t("platformChrome.gallery.tilePallet")} selected={tile === "pallet"} onClick={() => setTile("pallet")} icon={<Package className="h-5 w-5" aria-hidden />} />
        </div>
      </section>

      <section className="space-y-3">
        <SectionTitle title={t("platformChrome.gallery.badges")} />
        <div className="flex flex-wrap gap-2">
          <StatusBadge tone="pos" label={t("platformChrome.gallery.badgeWon")} />
          <StatusBadge tone="neg" label={t("platformChrome.gallery.badgeLost")} />
          <StatusBadge tone="warn" label={t("platformChrome.gallery.badgePending")} />
          <StatusBadge tone="info" label={t("platformChrome.gallery.badgeSent")} />
          <StatusBadge tone="y" label={t("platformChrome.gallery.badgeReview")} />
          <StatusBadge tone="n" label={t("platformChrome.gallery.badgeDraft")} />
        </div>
      </section>

      <section className="space-y-3">
        <SectionTitle title={t("platformChrome.gallery.kpis")} />
        <div className="grid gap-3 min-[861px]:grid-cols-4">
          <KpiCard label={t("platformChrome.gallery.kpiOpen")} value="128" footnote={t("platformChrome.gallery.kpiTarget")} icon={Package} highlighted delta="+4" spark={[4, 6, 5, 8, 9]} />
          <KpiCard label={t("platformChrome.gallery.kpiLate")} value="6" footnote={t("platformChrome.gallery.kpiVersus")} icon={Box} delta="−2" deltaTone="neg" spark={[8, 7, 6, 5, 4]} />
          <KpiCard label={t("platformChrome.gallery.kpiDock")} value="14" footnote={t("platformChrome.gallery.kpiToday")} icon={Package} />
          <KpiCardSkeleton />
        </div>
      </section>

      <section className="space-y-3">
        <SectionTitle title={t("platformChrome.gallery.tables")} />
        <PanelCard title={t("platformChrome.gallery.sampleTitle")}>
          <FixedTable
            rows={ROWS}
            rowKey={(row) => row.id}
            selectedKey={selected}
            onSelect={setSelected}
            columns={[
              { id: "id", header: t("platformChrome.gallery.order"), mono: true, render: (row) => row.id },
              { id: "customer", header: t("platformChrome.gallery.customer"), render: (row) => row.customer },
              { id: "amount", header: t("platformChrome.gallery.amount"), numeric: true, render: (row) => String(row.amount) },
            ]}
          />
        </PanelCard>
        <DynamicTable
          rows={ROWS}
          columns={columns}
          views={views}
          rowKey={(row) => row.id}
          searchLabel={t("platformChrome.gallery.search")}
          searchText={(row) => `${row.id} ${row.customer}`}
          exportLabel={t("platformChrome.gallery.export")}
          exportSelectedLabel={t("platformChrome.gallery.export")}
          columnsLabel={t("platformChrome.gallery.columns")}
          comfortableLabel={t("platformChrome.gallery.comfortable")}
          compactLabel={t("platformChrome.gallery.compact")}
          selectedLabel={t("platformChrome.gallery.selected")}
          showingLabel={(from, to, total) => `${from}–${to} / ${total}`}
          emptyTitle={t("platformChrome.gallery.emptyTitle")}
          emptyDetail={t("platformChrome.gallery.emptyDetail")}
          previousLabel={t("platformChrome.previous")}
          nextLabel={t("platformChrome.next")}
          exportName="design-system.csv"
          filters={[{ id: "open", label: t("platformChrome.gallery.filterOpen") }]}
          filterMatch={(row, active) => !active.includes("open") || row.open}
        />
      </section>

      <section className="grid gap-4 min-[861px]:grid-cols-2">
        <SectionTitle title={t("platformChrome.gallery.states")} />
        <EmptyState title={t("platformChrome.gallery.emptyTitle")} detail={t("platformChrome.gallery.emptyDetail")} />
        <ErrorState title={t("platformChrome.gallery.errorTitle")} detail={t("platformChrome.gallery.errorDetail")} retryLabel={t("platformChrome.gallery.retry")} onRetry={() => undefined} />
      </section>

      <section className="space-y-3">
        <SectionTitle title={t("platformChrome.gallery.charts")} />
        <div className="flex flex-wrap gap-2">
          {(["ready", "loading", "empty", "error"] as const).map((state) => (
            <Chip key={state} label={t(`platformChrome.gallery.${state}`)} selected={chartState === state} onClick={() => setChartState(state)} />
          ))}
        </div>
        <ChartCard
          title={t("platformChrome.gallery.sampleTitle")}
          categories={CATEGORIES}
          series={SERIES.map((item) => ({ ...item, name: t(`platformChrome.gallery.${item.name}`) }))}
          target={16}
          targetName={t("platformChrome.gallery.target")}
          state={chartState}
          emptyTitle={t("platformChrome.gallery.emptyTitle")}
          emptyDetail={t("platformChrome.gallery.emptyDetail")}
          errorTitle={t("platformChrome.gallery.errorTitle")}
          errorDetail={t("platformChrome.gallery.errorDetail")}
          retryLabel={t("platformChrome.gallery.retry")}
          onRetry={() => setChartState("ready")}
        />
      </section>

      <section className="space-y-3">
        <SectionTitle title={t("platformChrome.gallery.overlays")} />
        <div className="flex gap-2">
          <Button variant="primary" onClick={() => setModal(true)}>{t("platformChrome.gallery.openModal")}</Button>
          <Button variant="secondary" onClick={() => setDetail(true)}>{t("platformChrome.gallery.openDetail")}</Button>
        </div>
      </section>

      <Modal open={modal} title={t("platformChrome.gallery.modalTitle")} closeLabel={t("platformChrome.gallery.close")} onClose={() => setModal(false)}>
        <p className="text-[13px] text-cabina-t2">{t("platformChrome.gallery.sampleSubtitle")}</p>
      </Modal>
      <DetailPanel open={detail} title={t("platformChrome.gallery.detailTitle")} closeLabel={t("platformChrome.gallery.close")} onClose={() => setDetail(false)}>
        <p className="text-[13px] text-cabina-t2">{t("platformChrome.gallery.sampleSubtitle")}</p>
      </DetailPanel>
    </div>
  );
}

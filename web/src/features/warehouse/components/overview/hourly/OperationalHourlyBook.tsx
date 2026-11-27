"use client";

import type { OperationalHourlyView } from "@/types/operational-overview";
import { useTranslation } from "@/i18n/LanguageProvider";
import { panelClass } from "./hourlyFormat";

type Props = { data: OperationalHourlyView };

const PICKED_ALERT = 15;

const cell = (value: number | null) => (value == null ? "—" : value.toLocaleString());

export default function OperationalHourlyBook({ data }: Props) {
  const { t } = useTranslation();
  const rows = data.hours.filter((row) => !row.isFuture);
  const best = data.mostProductive?.hour ?? null;
  const sum = (key: "arrived" | "pickingStarted" | "pickingFinished" | "despatched") =>
    rows.reduce((total, row) => total + (row[key] ?? 0), 0);
  const last = rows[rows.length - 1];
  const totalNet = sum("arrived") - sum("despatched");
  const maxPickers = data.pickers.length;

  const cols = [
    "colHour",
    "colArrived",
    "colPickingStarted",
    "colPickingFinished",
    "colDespatched",
    "colNet",
    "colOpen",
    "colInPicked",
    "colActivePickers",
  ];

  const net = (value: number | null) =>
    value == null ? (
      "—"
    ) : (
      <span className={`font-semibold ${value > 0 ? "text-cabina-neg" : value < 0 ? "text-cabina-pos" : "text-cabina-t2"}`}>
        {value > 0 ? "+" : ""}
        {value}
      </span>
    );

  return (
    <div className={panelClass}>
      <div className="flex flex-wrap items-baseline justify-between gap-3 px-4 pt-3">
        <h3 className="font-plex text-lg font-normal text-cabina-t1">{t("operationalOverview.hourly.bookTitle")}</h3>
        <small className="text-xs text-cabina-t2">{t("operationalOverview.hourly.bookHint")}</small>
      </div>
      <div className="overflow-x-auto px-2 pb-2.5 pt-2">
        <table className="w-full min-w-[820px] border-collapse text-[13px] tabular-nums">
          <thead>
            <tr>
              {cols.map((col, index) => (
                <th
                  key={col}
                  scope="col"
                  className={`h-9 bg-th-bg px-2.5 py-2 align-bottom text-[12px] font-semibold leading-tight text-th-tx ${
                    index === 0 ? "border-b-2 border-th-accent text-left" : "border-b-2 border-th-accent text-right"
                  }`}
                >
                  {t(`operationalOverview.hourly.${col}`)}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {rows.map((row) => {
              const current = row.isCurrent;
              const tdClass = `border-b border-cabina-b1 px-2.5 py-1.5 text-right ${current ? "bg-cabina-y-soft font-semibold" : ""}`;
              return (
                <tr key={row.hour}>
                  <th
                    scope="row"
                    className={`border-b border-cabina-b1 px-2.5 py-1.5 text-left font-normal ${
                      current ? "bg-cabina-y-soft font-semibold shadow-[inset_3px_0_0_var(--y)]" : ""
                    }`}
                  >
                    {row.label}
                    {current ? ` · ${t("operationalOverview.hourly.current")}` : ""}
                    {row.label === best ? <span className="ml-1.5 text-cabina-y-ink">★</span> : null}
                  </th>
                  <td className={tdClass}>{cell(row.arrived)}</td>
                  <td className={tdClass}>{cell(row.pickingStarted)}</td>
                  <td className={tdClass}>{cell(row.pickingFinished)}</td>
                  <td className={tdClass}>{cell(row.despatched)}</td>
                  <td className={tdClass}>{net(row.net)}</td>
                  <td className={tdClass}>{cell(row.openOrders)}</td>
                  <td className={`${tdClass} font-semibold ${(row.inPicked ?? 0) >= PICKED_ALERT ? "text-cabina-neg" : ""}`}>
                    {cell(row.inPicked)}
                  </td>
                  <td className={tdClass}>{cell(row.activePickers)}</td>
                </tr>
              );
            })}
          </tbody>
          <tfoot>
            <tr className="font-bold">
              <th scope="row" className="border-t-[1.5px] border-cabina-t1 px-2.5 py-2 text-left">
                {t("operationalOverview.hourly.todayRow")}
              </th>
              {[sum("arrived"), sum("pickingStarted"), sum("pickingFinished"), sum("despatched")].map((value, i) => (
                <td key={i} className="border-t-[1.5px] border-cabina-t1 px-2.5 py-2 text-right">
                  {value.toLocaleString()}
                </td>
              ))}
              <td className="border-t-[1.5px] border-cabina-t1 px-2.5 py-2 text-right">{net(totalNet)}</td>
              <td className="border-t-[1.5px] border-cabina-t1 px-2.5 py-2 text-right">{cell(last?.openOrders ?? null)}</td>
              <td className="border-t-[1.5px] border-cabina-t1 px-2.5 py-2 text-right">{cell(last?.inPicked ?? null)}</td>
              <td className="border-t-[1.5px] border-cabina-t1 px-2.5 py-2 text-right">{maxPickers || "—"}</td>
            </tr>
          </tfoot>
        </table>
      </div>
    </div>
  );
}

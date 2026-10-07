import {
  BarChart3,
  CalendarDays,
  ChevronDown,
  CircleCheck,
  ClipboardList,
  Clock,
  Container,
  DollarSign,
  Home,
  Layers,
  LayoutDashboard,
  LineChart,
  Lock,
  Package,
  Percent,
  Receipt,
  RefreshCw,
  Settings,
  Target,
  TrendingUp,
  type LucideIcon,
} from "lucide-react";

/**
 * Static, illustrative mock of the Finances dashboard shown under the landing hero.
 * It never calls the API: figures are sample data and must stay generic.
 */

const NAV: Array<{ icon: LucideIcon; label: string; open?: boolean }> = [
  { icon: Home, label: "Home" },
  { icon: LineChart, label: "Customer KPI" },
  { icon: DollarSign, label: "Finances", open: true },
  { icon: BarChart3, label: "Commercial" },
  { icon: ClipboardList, label: "Warehouse" },
  { icon: Container, label: "Transport" },
  { icon: Package, label: "Rates" },
  { icon: Settings, label: "Settings" },
];

const CARDS: Array<{ label: string; value: string; icon: LucideIcon; tone: "brand" | "neutral" | "mid" }> = [
  { label: "Total Budget", value: "$1,020,000", icon: Target, tone: "brand" },
  { label: "Total Invoiced", value: "$181,900", icon: Receipt, tone: "neutral" },
  { label: "In Progress", value: "$52,500", icon: Clock, tone: "neutral" },
  { label: "Total Executed", value: "$234,400", icon: CircleCheck, tone: "neutral" },
  { label: "Closing Forecast", value: "$987,500", icon: TrendingUp, tone: "neutral" },
  { label: "% Compl. Forecast", value: "96.8%", icon: Percent, tone: "mid" },
];

const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct"];
const INVOICED = [842, 812, 855, 859, 883, 872, 843, 859, 883, 988];
const COMPLIANCE = [98, 94, 101, 97, 102, 100, 96, 99, 104, 97];

const ROWS: Array<{ bl: string; budget: string; forecast: string; pct: string; tone: "pos" | "mid" | "neg" | "" }> = [
  { bl: "FTL", budget: "420,000", forecast: "398,200", pct: "94.81%", tone: "mid" },
  { bl: "LTL", budget: "180,000", forecast: "186,800", pct: "103.78%", tone: "pos" },
  { bl: "WH QUICK", budget: "220,000", forecast: "232,874", pct: "105.85%", tone: "pos" },
  { bl: "DRAYAGE", budget: "120,000", forecast: "103,500", pct: "86.25%", tone: "neg" },
  { bl: "AIR", budget: "80,000", forecast: "66,126", pct: "82.66%", tone: "neg" },
  { bl: "TOTAL", budget: "1,020,000", forecast: "987,500", pct: "96.81%", tone: "" },
];

const TONE_CELL = {
  pos: "bg-ledger-pos-bg text-ledger-pos font-semibold",
  mid: "bg-ledger-mid-bg text-ledger-mid font-semibold",
  neg: "bg-ledger-neg-bg text-ledger-neg font-semibold",
  "": "",
} as const;

function MonthlyChart() {
  const w = 640;
  const h = 220;
  const pl = 44;
  const pr = 40;
  const pt = 22;
  const pb = 24;
  const iw = w - pl - pr;
  const ih = h - pt - pb;
  const max = 1200;
  const bw = iw / MONTHS.length;
  const y = (v: number) => pt + ih - (ih * v) / max;
  const yPct = (v: number) => pt + ih - (ih * v) / 120;
  const x = (i: number) => pl + i * bw + bw / 2;
  const line = COMPLIANCE.map((v, i) => `${x(i)},${yPct(v)}`).join(" ");

  return (
    <svg viewBox={`0 0 ${w} ${h}`} className="block w-full" role="img" aria-label="Total invoiced by month">
      {[0, 1, 2, 3, 4].map((i) => {
        const gy = pt + (ih * i) / 4;
        return (
          <g key={i}>
            <line x1={pl} x2={w - pr} y1={gy} y2={gy} stroke="#E8E4DA" />
            <text x={pl - 6} y={gy + 3} textAnchor="end" fontSize="9" fill="#8D887D">
              ${Math.round(max * (1 - i / 4))}K
            </text>
            <text x={w - pr + 6} y={gy + 3} fontSize="9" fill="#8D887D">
              {Math.round(120 * (1 - i / 4))}%
            </text>
          </g>
        );
      })}
      {INVOICED.map((v, i) => (
        <g key={MONTHS[i]}>
          <rect
            x={x(i) - bw * 0.26}
            y={y(v)}
            width={bw * 0.52}
            height={pt + ih - y(v)}
            fill={i === INVOICED.length - 1 ? "#A9A498" : "#1C1B19"}
          />
          <text x={x(i)} y={h - 8} textAnchor="middle" fontSize="9" fill="#8D887D">
            {MONTHS[i]}
          </text>
        </g>
      ))}
      <polyline points={line} fill="none" stroke="#B8860B" strokeWidth="2" />
      {COMPLIANCE.map((v, i) => (
        <g key={`c-${MONTHS[i]}`}>
          <circle cx={x(i)} cy={yPct(v)} r="2.6" fill="#B8860B" />
          <text x={x(i)} y={yPct(v) - 7} textAnchor="middle" fontSize="9" fontWeight="600" fill="#B8860B">
            {v}%
          </text>
        </g>
      ))}
    </svg>
  );
}

export default function PlatformPreview({ label }: { label: string }) {
  return (
    <div
      role="img"
      aria-label={label}
      className="overflow-hidden rounded-xl bg-ledger-surface text-left text-ledger-ink shadow-[0_40px_90px_rgba(0,0,0,0.3),0_0_0_1px_rgba(0,0,0,0.08)]"
    >
      <div className="flex h-9 items-center gap-1.5 border-b border-ledger-rule bg-[#ECE8DF] px-3.5" aria-hidden>
        <span className="h-2.5 w-2.5 rounded-full bg-[#C9C3B5]" />
        <span className="h-2.5 w-2.5 rounded-full bg-[#C9C3B5]" />
        <span className="h-2.5 w-2.5 rounded-full bg-[#C9C3B5]" />
        <span className="ml-3 flex max-w-md flex-1 items-center gap-1.5 truncate rounded bg-white px-3 py-1 text-[11px] text-ledger-ink-2">
          <Lock className="h-3 w-3 shrink-0" />
          controltower.quick.us/platform/finances/dashboard
        </span>
      </div>

      <div className="flex" aria-hidden>
        <aside className="hidden w-44 shrink-0 bg-[#161616] py-3 text-[11.5px] text-[#B9B5AC] lg:block">
          <p className="px-4 pb-3 text-[12px] font-semibold text-white">
            <span className="text-quick-yellow">QUICK</span> Control Tower
          </p>
          {NAV.map((item) => (
            <div key={item.label}>
              <div className="flex items-center gap-2.5 px-4 py-1.5">
                <item.icon className="h-3.5 w-3.5 text-quick-yellow" />
                {item.label}
              </div>
              {item.open ? (
                <div className="ml-6 mr-3 border-l border-white/15 pl-2">
                  <div className="flex items-center gap-2 rounded bg-quick-yellow/10 px-2 py-1.5 font-semibold text-quick-yellow shadow-[inset_2px_0_0_#FDD402]">
                    <LayoutDashboard className="h-3 w-3" />
                    Dashboard
                  </div>
                  <div className="flex items-center gap-2 px-2 py-1.5">
                    <Settings className="h-3 w-3" />
                    Settings
                  </div>
                </div>
              ) : null}
            </div>
          ))}
        </aside>

        <div className="min-w-0 flex-1 bg-ledger-paper p-3 sm:p-4">
          <div className="flex flex-wrap items-end justify-between gap-2">
            <div>
              <p className="text-[9.5px] font-semibold tracking-[0.16em] text-ledger-ink-3">FINANCES</p>
              <p className="font-serif text-xl leading-tight sm:text-2xl">Financial Analysis</p>
            </div>
            <div className="hidden items-center gap-1.5 text-[10.5px] font-medium sm:flex">
              <span className="flex items-center gap-1.5 rounded border border-ledger-rule bg-ledger-surface px-2 py-1">
                <CalendarDays className="h-3 w-3" /> October 2026 <ChevronDown className="h-3 w-3" />
              </span>
              <span className="flex items-center gap-1.5 rounded border border-ledger-rule bg-ledger-surface px-2 py-1">
                <Layers className="h-3 w-3" /> All business lines <ChevronDown className="h-3 w-3" />
              </span>
              <span className="flex items-center gap-1.5 rounded border border-ledger-rule bg-ledger-surface px-2 py-1">
                <RefreshCw className="h-3 w-3" /> Refresh
              </span>
            </div>
          </div>

          <div className="mt-3 grid grid-cols-2 gap-2 sm:grid-cols-3 xl:grid-cols-6">
            {CARDS.map((card) => (
              <div
                key={card.label}
                className={`rounded-md border border-l-[3px] border-ledger-rule bg-ledger-surface px-2.5 py-2 ${
                  card.tone === "neutral" ? "border-l-ledger-neutral" : "border-l-quick-yellow"
                }`}
              >
                <div className="flex items-start justify-between gap-1">
                  <p className="text-[8.5px] font-semibold uppercase leading-tight tracking-wide text-ledger-ink-2">
                    {card.label}
                  </p>
                  <span
                    className={`grid h-5 w-5 shrink-0 place-items-center rounded ${
                      card.tone === "neutral" ? "bg-ledger-neutral-bg text-ledger-ink-2" : "bg-ledger-mid-bg text-ledger-mid"
                    }`}
                  >
                    <card.icon className="h-3 w-3" />
                  </span>
                </div>
                <p className="mt-1 text-[15px] font-semibold tabular-nums tracking-tight sm:text-base">{card.value}</p>
                {card.tone === "mid" ? (
                  <div className="mt-1.5 h-[3px] overflow-hidden rounded bg-ledger-rule-soft">
                    <div className="h-full w-[96.8%] rounded bg-quick-yellow" />
                  </div>
                ) : null}
              </div>
            ))}
          </div>

          <div className="mt-2 grid gap-2 lg:grid-cols-[1.25fr_1fr]">
            <div className="rounded-md border border-ledger-rule bg-ledger-surface">
              <div className="border-b border-ledger-rule-soft px-3 py-2">
                <p className="text-[11.5px] font-semibold">Total Invoiced by Month</p>
                <p className="text-[10px] text-ledger-ink-3">YTD monthly totals with compliance overlay</p>
              </div>
              <div className="p-2">
                <MonthlyChart />
              </div>
            </div>

            <div className="overflow-hidden rounded-md border border-ledger-rule bg-ledger-surface">
              <div className="border-b border-ledger-rule-soft px-3 py-2">
                <p className="text-[11.5px] font-semibold">Budget Compliance by business line</p>
                <p className="text-[10px] text-ledger-ink-3">5 rows</p>
              </div>
              <table className="w-full border-collapse text-[10.5px] tabular-nums">
                <thead>
                  <tr className="border-b-2 border-quick-yellow bg-[#2A2925] text-[9px] font-semibold tracking-wide text-[#F4F1E8]">
                    <th className="px-2.5 py-1.5 text-left">BL</th>
                    <th className="px-2.5 py-1.5 text-right">BUDGET</th>
                    <th className="px-2.5 py-1.5 text-right">CLOSING FORECAST</th>
                    <th className="px-2.5 py-1.5 text-right">% COMPL.</th>
                  </tr>
                </thead>
                <tbody>
                  {ROWS.map((row) => (
                    <tr
                      key={row.bl}
                      className={
                        row.bl === "TOTAL"
                          ? "border-t border-ledger-ink bg-ledger-neutral-bg font-bold"
                          : "border-b border-ledger-rule-soft"
                      }
                    >
                      <td className="px-2.5 py-1.5 text-left font-semibold">{row.bl}</td>
                      <td className="px-2.5 py-1.5 text-right">{row.budget}</td>
                      <td className="px-2.5 py-1.5 text-right">{row.forecast}</td>
                      <td className={`px-2.5 py-1.5 text-right ${TONE_CELL[row.tone]}`}>{row.pct}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}

"use client";

import { Check, DollarSign, FileText, Package, Sparkles, type LucideIcon } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { useTranslation } from "@/i18n/LanguageProvider";

const STEP_GAP_MS = 1150;
const NEXT_AGENT_MS = 3200;

type AgentId = "quoting" | "documents" | "invoice" | "asn";

type AgentDef = {
  id: AgentId;
  icon: LucideIcon;
  steps: readonly string[];
};

const QUOTE_SERVICES = ["local", "ftl", "ltl", "dray", "cross", "warehousing"] as const;
type QuoteService = (typeof QUOTE_SERVICES)[number];

const AGENTS: readonly AgentDef[] = [
  { id: "quoting", icon: Sparkles, steps: ["read", "identify", "check", "rate", "draft"] },
  { id: "documents", icon: FileText, steps: ["receive", "read", "score", "order", "flag"] },
  { id: "invoice", icon: DollarSign, steps: ["collect", "rates", "missing", "build", "finance"] },
  { id: "asn", icon: Package, steps: ["read", "compare", "diff", "notify", "wait"] },
];

export type AgentRequest = { index: number; nonce: number };

function itemKey(id: AgentId, leaf: string) {
  return `landing.stage.agents.items.${id}.${leaf}`;
}

type AgentConsoleProps = {
  request: AgentRequest | null;
  onActive: (index: number) => void;
};

export function AgentConsole({ request, onActive }: AgentConsoleProps) {
  const { t } = useTranslation();
  const [index, setIndex] = useState(0);
  const [step, setStep] = useState(0);
  const [quoteService, setQuoteService] = useState<QuoteService>("dray");
  const [serviceNonce, setServiceNonce] = useState(0);
  const [reduce, setReduce] = useState(false);
  const rootRef = useRef<HTMLDivElement>(null);
  const barRef = useRef<HTMLElement>(null);
  const onActiveRef = useRef(onActive);
  const indexRef = useRef(0);
  const stepRef = useRef(0);
  const pinnedRef = useRef(false);
  const handledService = useRef(0);
  const requestNonce = request?.nonce ?? 0;
  const requestIndex = request?.index ?? 0;
  const agent = AGENTS[index];
  const done = step >= agent.steps.length;
  const Icon = agent.icon;

  useEffect(() => {
    onActiveRef.current = onActive;
  }, [onActive]);

  useEffect(() => {
    if (!barRef.current) return;
    const width = Math.min(100, (Math.max(0, step) / agent.steps.length) * 100);
    barRef.current.style.width = `${width}%`;
  }, [agent.steps.length, step]);

  useEffect(() => {
    const media = window.matchMedia("(prefers-reduced-motion: reduce)");
    const apply = () => setReduce(media.matches);
    apply();
    media.addEventListener("change", apply);
    return () => media.removeEventListener("change", apply);
  }, []);

  useEffect(() => {
    const root = rootRef.current;
    if (!root) return;
    const media = window.matchMedia("(prefers-reduced-motion: reduce)");
    let visible = false;
    let timer = 0;

    const show = (agentIndex: number, nextStep: number) => {
      indexRef.current = agentIndex;
      stepRef.current = nextStep;
      setIndex(agentIndex);
      setStep(nextStep);
      onActiveRef.current(agentIndex);
    };

    const schedule = () => {
      window.clearTimeout(timer);
      if (!visible || document.hidden) return;
      const count = AGENTS[indexRef.current].steps.length;
      if (media.matches) {
        show(indexRef.current, count);
        return;
      }
      if (stepRef.current < count) {
        timer = window.setTimeout(() => {
          show(indexRef.current, stepRef.current + 1);
          schedule();
        }, STEP_GAP_MS);
        return;
      }
      if (!pinnedRef.current) {
        timer = window.setTimeout(() => {
          show((indexRef.current + 1) % AGENTS.length, 0);
          schedule();
        }, NEXT_AGENT_MS);
      }
    };

    if (serviceNonce !== handledService.current) {
      handledService.current = serviceNonce;
      pinnedRef.current = true;
      const quoting = AGENTS.findIndex((item) => item.id === "quoting");
      show(quoting, media.matches ? AGENTS[quoting].steps.length : 0);
    } else if (requestNonce > 0) {
      pinnedRef.current = true;
      show(requestIndex, media.matches ? AGENTS[requestIndex].steps.length : 0);
    }

    const observer = new IntersectionObserver(([entry]) => {
      visible = entry.isIntersecting;
      if (visible && !document.hidden) schedule();
      else window.clearTimeout(timer);
    }, { threshold: 0.35 });
    observer.observe(root);
    const onVisibility = () => {
      if (document.hidden || !visible) window.clearTimeout(timer);
      else schedule();
    };
    document.addEventListener("visibilitychange", onVisibility);

    return () => {
      observer.disconnect();
      document.removeEventListener("visibilitychange", onVisibility);
      window.clearTimeout(timer);
    };
  }, [requestIndex, requestNonce, serviceNonce]);

  return (
    <div ref={rootRef} className="flex min-h-[520px] flex-col overflow-hidden rounded-[18px] border border-grafito-line bg-gradient-to-b from-[#171a1f] to-[#111317] shadow-pop max-[560px]:min-h-0" aria-live="polite">
      <div className="flex flex-wrap items-center gap-3 border-b border-grafito-line px-5 py-4">
        <span className="grid h-10 w-10 shrink-0 place-items-center rounded-[11px] bg-cabina-y text-grafito-ink">
          <Icon className="h-5 w-5" aria-hidden />
        </span>
        <span className="min-w-[12rem] flex-1">
          <b className="block text-base font-semibold">{t(itemKey(agent.id, "name"))}</b>
          <span className="block truncate font-mono text-[13px] text-grafito-d2">
            {agent.id === "quoting"
              ? t(`landing.stage.agents.items.quoting.services.${quoteService}.request`)
              : t(itemKey(agent.id, "input"))}
          </span>
        </span>
        <span className="ml-auto inline-flex h-7 shrink-0 items-center gap-2 whitespace-nowrap rounded-lg bg-cabina-y/15 px-[11px] text-[12.5px] font-semibold text-cabina-y">
          <i aria-hidden className="h-1.5 w-1.5 rounded-full bg-cabina-y" />
          {t("landing.stage.agents.example")}
        </span>
      </div>
      <div className="h-1 bg-grafito-ink3">
        <i ref={barRef} className="block h-full w-0 bg-cabina-y transition-[width] duration-500 motion-reduce:transition-none" />
      </div>
      {agent.id === "quoting" ? (
        <div className="flex flex-wrap gap-2 px-5 pt-4" role="group" aria-label={t("landing.stage.agents.items.quoting.name")}>
          {QUOTE_SERVICES.map((service) => (
            <button
              key={service}
              type="button"
              aria-pressed={quoteService === service}
              onClick={() => {
                setQuoteService(service);
                setServiceNonce((value) => value + 1);
              }}
              className={`inline-flex min-h-9 items-center rounded-lg border px-3 text-[13px] font-semibold max-[560px]:min-h-11 ${
                quoteService === service ? "border-cabina-y bg-cabina-y text-grafito-ink" : "border-grafito-line text-grafito-d1"
              }`}
            >
              {t(`landing.stage.agents.items.quoting.services.${service}.name`)}
            </button>
          ))}
        </div>
      ) : null}
      <ol className="flex-1 px-5 py-2">
        {agent.steps.map((stepId, stepIndex) => {
          const state = stepIndex < step ? "done" : stepIndex === step ? "run" : "wait";
          const detail = agent.id === "quoting" && (stepId === "read" || stepId === "identify" || stepId === "check")
            ? t(`landing.stage.agents.items.quoting.services.${quoteService}.${stepId === "read" ? "step1" : stepId === "identify" ? "step2" : "step3"}`)
            : t(itemKey(agent.id, `steps.${stepId}.detail`));
          return (
            <li key={stepId} className={`grid grid-cols-[28px_1fr] gap-3 border-b border-dashed border-grafito-line py-[11px] last:border-b-0 ${state === "wait" ? "opacity-35" : "opacity-100"}`}>
              <span className={`mt-px grid h-6 w-6 place-items-center rounded-full border-[1.5px] ${state === "done" ? "border-cabina-y bg-cabina-y text-grafito-ink" : state === "run" && !reduce ? "animate-spin border-cabina-y border-t-transparent" : "border-grafito-line2"}`}>
                {state === "done" ? <Check className="h-3.5 w-3.5" aria-hidden /> : null}
              </span>
              <span className="min-w-0">
                <b className="block text-[15px] font-semibold">{t(itemKey(agent.id, `steps.${stepId}.title`))}</b>
                <code className="mt-0.5 block truncate font-mono text-[13px] text-grafito-d2">
                  {stepIndex <= step ? detail : "…"}
                </code>
              </span>
            </li>
          );
        })}
      </ol>
      <div className={`mx-5 mb-[18px] flex flex-wrap items-center gap-3.5 rounded-xl bg-white px-4 py-3.5 text-grafito-ink transition motion-reduce:transition-none ${done ? "translate-y-0 opacity-100" : "pointer-events-none translate-y-2 opacity-0"}`}>
        <span className="grid h-10 w-10 shrink-0 place-items-center rounded-[11px] bg-cabina-y text-grafito-ink">
          <Check className="h-5 w-5" aria-hidden />
        </span>
        <span className="min-w-[12rem] flex-1">
          <b className="block text-[15px] font-semibold">{t(itemKey(agent.id, "result.title"))}</b>
          <span className="block text-[13px] text-cabina-t2">{t(itemKey(agent.id, "result.text"))}</span>
        </span>
      </div>
    </div>
  );
}

export const AGENT_DEFS = AGENTS;

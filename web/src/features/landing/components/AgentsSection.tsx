"use client";

import { useState } from "react";
import { useTranslation } from "@/i18n/LanguageProvider";
import { AGENT_DEFS, AgentConsole, type AgentRequest } from "@/features/landing/components/AgentConsole";

export function AgentsSection() {
  const { t } = useTranslation();
  const [active, setActive] = useState(0);
  const [request, setRequest] = useState<AgentRequest | null>(null);

  return (
    <section id="agentes" data-page-section data-landing-scene="word" className="flex min-h-[100svh] flex-col justify-center px-6 py-24 min-[961px]:px-8">
      <div className="mx-auto grid w-full min-w-0 max-w-[1280px] items-center gap-12 min-[1101px]:grid-cols-[400px_1fr]">
        <div className="min-w-0">
          <div data-dot-anchor data-word={t("landing.stage.words.agents")} aria-hidden className="h-[clamp(84px,10vw,124px)] w-full" />
          <h2 className="mt-1.5 max-w-[16ch] text-[clamp(26px,2.6vw,36px)] font-semibold leading-[1.15] tracking-[-0.02em]">{t("landing.stage.agents.title")}</h2>
          <p className="mt-3 text-[16.5px] text-grafito-d2">{t("landing.stage.agents.lead")}</p>
          <div role="tablist" className="mt-6 flex gap-0.5 overflow-x-auto min-[1101px]:flex-col">
            {AGENT_DEFS.map((agent, agentIndex) => {
              const selected = agentIndex === active;
              return (
                <button
                  key={agent.id}
                  type="button"
                  role="tab"
                  aria-selected={selected}
                  onClick={() => setRequest({ index: agentIndex, nonce: Date.now() })}
                  className={`shrink-0 rounded-xl border px-3.5 py-2.5 text-left max-[1100px]:w-[220px] min-[1101px]:shrink ${selected ? "border-grafito-line bg-grafito-ink2" : "border-transparent hover:bg-grafito-ink2"}`}
                >
                  <b className="block text-[15px] font-semibold">{t(`landing.stage.agents.items.${agent.id}.name`)}</b>
                  <span className="mt-0.5 block text-[13.5px] text-grafito-d3">{t(`landing.stage.agents.items.${agent.id}.text`)}</span>
                </button>
              );
            })}
          </div>
          <a href="#equipo" className="mt-4 flex max-w-[320px] items-center gap-3 rounded-xl border border-grafito-line py-1.5 pl-1.5 pr-3 hover:border-grafito-line2 hover:bg-grafito-ink2">
            <img src="/images/landing/team/brayan.png" alt="" className="h-[38px] w-[38px] rounded-full object-cover" />
            <span>
              <b className="block text-sm font-semibold">{t("landing.stage.agents.owner.name")}</b>
              <span className="block text-[12.5px] text-grafito-d2">{t("landing.stage.agents.owner.role")}</span>
            </span>
          </a>
        </div>
        <div className="min-w-0">
          <AgentConsole request={request} onActive={setActive} />
        </div>
      </div>
    </section>
  );
}

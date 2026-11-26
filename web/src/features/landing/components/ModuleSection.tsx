"use client";

import { useTranslation } from "@/i18n/LanguageProvider";
import { MODULE_OWNERS, MODULE_SECTIONS, type ModuleSectionDef } from "@/features/landing/model/module-views";
import { ViewShowcase, type ShowcaseView } from "@/features/landing/components/ViewShowcase";
import { Warehouse3DTour } from "@/features/landing/components/Warehouse3DTour";

function ModuleBlock({ section }: { section: ModuleSectionDef }) {
  const { t } = useTranslation();
  const owner = MODULE_OWNERS[section.owner];
  const views: ShowcaseView[] = section.views.map((view) => ({
    title: t(view.titleKey),
    text: t(view.textKey),
    url: view.url,
    image: view.image,
    durationMs: view.durationMs,
    render: view.tour ? (playing) => <Warehouse3DTour playing={playing} /> : undefined,
  }));

  return (
    <section id={section.id} data-page-section data-landing-scene="word" className="flex min-h-[100svh] flex-col justify-center px-6 py-24 min-[961px]:px-8">
      <ViewShowcase
        views={views}
        exampleLabel={t("landing.stage.example")}
        intro={
          <>
            <div data-dot-anchor data-word={t(section.wordKey)} aria-hidden className="h-[clamp(84px,10vw,124px)] w-full" />
            <h2 className="sr-only">{t(section.wordKey)}</h2>
            <p className="mt-3 text-[16.5px] text-grafito-d2">{t(section.leadKey)}</p>
          </>
        }
        after={
          <a href="#equipo" className="mt-4 flex max-w-[320px] items-center gap-3 rounded-xl border border-grafito-line py-1.5 pl-1.5 pr-3 hover:border-grafito-line2 hover:bg-grafito-ink2">
            <img src={owner.photo} alt="" className="h-[38px] w-[38px] rounded-full object-cover" />
            <span>
              <b className="block text-sm font-semibold">{t(owner.nameKey)}</b>
              <span className="block text-[12.5px] text-grafito-d2">{t(owner.roleKey)}</span>
            </span>
          </a>
        }
      />
    </section>
  );
}

export function ModuleSections() {
  return (
    <>
      {MODULE_SECTIONS.map((section) => (
        <ModuleBlock key={section.id} section={section} />
      ))}
    </>
  );
}

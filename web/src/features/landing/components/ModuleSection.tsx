"use client";

import Image from "next/image";
import { useTranslation } from "@/i18n/LanguageProvider";
import { MODULE_OWNERS, MODULE_SECTIONS, type ModuleSectionDef } from "@/features/landing/model/module-views";
import { ViewShowcase, type ShowcaseView } from "@/features/landing/components/ViewShowcase";

function ModuleBlock({ section }: { section: ModuleSectionDef }) {
  const { t } = useTranslation();
  const owner = MODULE_OWNERS[section.owner];
  const views: ShowcaseView[] = section.views.map((view) => ({
    title: t(view.titleKey),
    text: t(view.textKey),
    url: view.url,
    image: view.image,
  }));

  return (
    <section id={section.id} data-landing-scene="word" className="flex min-h-[100svh] flex-col justify-center px-6 pb-16 pt-24 min-[961px]:px-8 min-[1101px]:justify-center min-[1101px]:pb-12 min-[1101px]:pt-[88px]">
      <ViewShowcase
        group={section.id}
        listLabel={t(section.titleKey)}
        views={views}
        exampleLabel={t("landing.stage.example")}
        intro={
          <>
            <div data-dot-anchor data-word={t(section.wordKey)} aria-hidden className="h-[clamp(84px,10vw,124px)] w-full" />
            <h2 className="mt-3 text-balance text-[clamp(26px,2.6vw,36px)] font-semibold leading-[1.15] tracking-[-0.02em]">{t(section.titleKey)}</h2>
            <p className="mt-3 text-[16.5px] text-grafito-d2">{t(section.leadKey)}</p>
          </>
        }
        after={
          <a href="#equipo" className="mt-4 flex max-w-[320px] items-center gap-3 rounded-xl border border-grafito-line py-1.5 pl-1.5 pr-3 hover:border-grafito-line2 hover:bg-grafito-ink2">
            <Image src={owner.photo} alt="" width={76} height={76} sizes="38px" className="h-[38px] w-[38px] rounded-full object-cover" />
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

export function ModuleSection({ id }: { id: string }) {
  const section = MODULE_SECTIONS.find((item) => item.id === id);
  if (!section) return null;
  return <ModuleBlock section={section} />;
}

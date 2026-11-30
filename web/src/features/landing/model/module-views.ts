/**
 * Por validar: las seis imágenes nuevas son ilustraciones con datos ficticios,
 * en inglés para ambos idiomas. Hay que reemplazarlas por capturas reales sin datos internos:
 * - views/wh_inbound_asn.jpg — ASN de entrada
 * - views/wh_picking.jpg — picking
 * - views/wh_outbound.jpg — salidas
 * - views/wh_doors.jpg — muelles
 * - views/wh_inventory.jpg — inventario
 * - views/fin_projections.jpg — proyecciones
 * El resto de views/ y finanzas.jpg también siguen pendientes de captura real.
 */
export type ModuleOwnerId = "alfonso" | "yesnery" | "mauricio";

export type ModuleViewDef = {
  titleKey: string;
  textKey: string;
  url: string;
  image?: string;
};

export type ModuleSectionDef = {
  id: string;
  wordKey: string;
  titleKey: string;
  leadKey: string;
  owner: ModuleOwnerId;
  views: ModuleViewDef[];
};

export const MODULE_OWNERS: Record<ModuleOwnerId, { nameKey: string; roleKey: string; photo: string }> = {
  alfonso: {
    nameKey: "landing.stage.modules.owners.alfonso.name",
    roleKey: "landing.stage.modules.owners.alfonso.role",
    photo: "/images/landing/team/alfonso.png",
  },
  yesnery: {
    nameKey: "landing.stage.modules.owners.yesnery.name",
    roleKey: "landing.stage.modules.owners.yesnery.role",
    photo: "/images/landing/team/yesnery.png",
  },
  mauricio: {
    nameKey: "landing.stage.modules.owners.mauricio.name",
    roleKey: "landing.stage.modules.owners.mauricio.role",
    photo: "/images/landing/team/mauricio.png",
  },
};

const warehouse = "landing.stage.modules.warehouse.views";
const kpis = "landing.stage.modules.kpis.views";
const finance = "landing.stage.modules.finance.views";
const commercial = "landing.stage.modules.commercial.views";

export const MODULE_SECTIONS: ModuleSectionDef[] = [
  {
    id: "m-wh",
    wordKey: "landing.stage.modules.warehouse.word",
    titleKey: "landing.stage.modules.warehouse.title",
    leadKey: "landing.stage.modules.warehouse.lead",
    owner: "alfonso",
    views: [
      { titleKey: `${warehouse}.inbound.title`, textKey: `${warehouse}.inbound.text`, url: "warehouse/receiving", image: "/images/landing/views/wh_inbound_asn.jpg" },
      { titleKey: `${warehouse}.picking.title`, textKey: `${warehouse}.picking.text`, url: "operational-overview?view=picking", image: "/images/landing/views/wh_picking.jpg" },
      { titleKey: `${warehouse}.outbound.title`, textKey: `${warehouse}.outbound.text`, url: "operational-overview?view=out", image: "/images/landing/views/wh_outbound.jpg" },
      { titleKey: `${warehouse}.doors.title`, textKey: `${warehouse}.doors.text`, url: "warehouse/receiving/dashboard", image: "/images/landing/views/wh_doors.jpg" },
      { titleKey: `${warehouse}.inventory.title`, textKey: `${warehouse}.inventory.text`, url: "warehouse/storage", image: "/images/landing/views/wh_inventory.jpg" },
    ],
  },
  {
    id: "m-kpi",
    wordKey: "landing.stage.modules.kpis.word",
    titleKey: "landing.stage.modules.kpis.title",
    leadKey: "landing.stage.modules.kpis.lead",
    owner: "alfonso",
    views: [
      { titleKey: `${kpis}.inbound.title`, textKey: `${kpis}.inbound.text`, url: "customer-kpi/inbound", image: "/images/landing/views/kpi_in.jpg" },
      { titleKey: `${kpis}.outbound.title`, textKey: `${kpis}.outbound.text`, url: "customer-kpi/outbound", image: "/images/landing/views/kpi_out.jpg" },
      { titleKey: `${kpis}.volume.title`, textKey: `${kpis}.volume.text`, url: "customer-kpi/outbound?tab=volume", image: "/images/landing/views/kpi_vol.jpg" },
      { titleKey: `${kpis}.stream.title`, textKey: `${kpis}.stream.text`, url: "customer-kpi/outbound?tab=value-stream", image: "/images/landing/views/kpi_vsm.jpg" },
    ],
  },
  {
    id: "m-fin",
    wordKey: "landing.stage.modules.finance.word",
    titleKey: "landing.stage.modules.finance.title",
    leadKey: "landing.stage.modules.finance.lead",
    owner: "yesnery",
    views: [
      { titleKey: `${finance}.dashboard.title`, textKey: `${finance}.dashboard.text`, url: "finances/dashboard", image: "/images/landing/finanzas.jpg" },
      { titleKey: `${finance}.projections.title`, textKey: `${finance}.projections.text`, url: "finances/dashboard?tab=projections", image: "/images/landing/views/fin_projections.jpg" },
      { titleKey: `${finance}.budget.title`, textKey: `${finance}.budget.text`, url: "finances/dashboard?tab=budget", image: "/images/landing/views/fin_budget.jpg" },
      { titleKey: `${finance}.ytd.title`, textKey: `${finance}.ytd.text`, url: "finances/dashboard?tab=ytd", image: "/images/landing/views/fin_ytd.jpg" },
      { titleKey: `${finance}.billing.title`, textKey: `${finance}.billing.text`, url: "finances/billing", image: "/images/landing/views/fin_bill.jpg" },
    ],
  },
  {
    id: "m-com",
    wordKey: "landing.stage.modules.commercial.word",
    titleKey: "landing.stage.modules.commercial.title",
    leadKey: "landing.stage.modules.commercial.lead",
    owner: "mauricio",
    views: [
      { titleKey: `${commercial}.funnel.title`, textKey: `${commercial}.funnel.text`, url: "commercial", image: "/images/landing/views/com_funnel.jpg" },
      { titleKey: `${commercial}.pipeline.title`, textKey: `${commercial}.pipeline.text`, url: "commercial/dashboard?tab=pipeline", image: "/images/landing/views/com_pipe.jpg" },
      { titleKey: `${commercial}.won.title`, textKey: `${commercial}.won.text`, url: "commercial/dashboard?tab=won", image: "/images/landing/views/com_won.jpg" },
      { titleKey: `${commercial}.priority.title`, textKey: `${commercial}.priority.text`, url: "commercial/dashboard?tab=priority", image: "/images/landing/views/com_prio.jpg" },
    ],
  },
];

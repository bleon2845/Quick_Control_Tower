"use client";

import { FormEvent, ReactNode, useEffect, useRef, useState } from "react";
import Link from "next/link";
import {
  Archive,
  ArrowDown,
  ArrowLeft,
  ArrowRight,
  Box,
  Check,
  Container,
  Copy,
  Cylinder,
  Eraser,
  Layers,
  MapPin,
  MoreHorizontal,
  Package,
  Plane,
  Shield,
  Ship,
  Snowflake,
  TriangleAlert,
  Truck,
  type LucideIcon,
} from "lucide-react";
import {
  apiListPublicQuoteBdms,
  apiListPublicQuotePorts,
  apiListPublicQuoteStates,
  apiListPublicQuoteZips,
  apiLookupPublicQuoteZip,
  apiSearchPublicQuoteCities,
  apiSearchPublicQuoteCustomers,
  apiSubmitPublicQuote,
  apiUpdateFreightQuote,
} from "@/lib/api";
import { apiSubmitClientQuoteRequest } from "@/features/quotes/api/client-quote-request";
import type {
  PublicQuoteCityMatch,
  FreightQuoteDetail,
  PublicQuoteCreated,
  PublicQuoteCustomerOption,
  PublicQuoteLocationMatch,
  PublicQuotePort,
  PublicQuoteStateOption,
} from "@/types/public-quotes";
import { dialCode, PHONE_COUNTRIES } from "@/features/quotes/model/phone-countries";
import { useTranslation } from "@/i18n/LanguageProvider";

const SERVICE_TYPES: Array<{ value: string; label: string; icon: LucideIcon }> = [
  { value: "FTL", label: "FTL", icon: Truck },
  { value: "LTL", label: "LTL", icon: Package },
  { value: "Local", label: "Local", icon: Package },
  { value: "Drayage", label: "Drayage", icon: Ship },
];

const PRIMARY_EQUIPMENT: Array<{ value: string; label: string; icon: LucideIcon }> = [
  { value: "Dry Van 53'", label: "Dry van", icon: Truck },
  { value: "Reefer", label: "Reefer", icon: Snowflake },
  { value: "Flatbed", label: "Flatbed", icon: Container },
  { value: "Step Deck", label: "Step deck", icon: Layers },
];

const MORE_EQUIPMENT: Array<{ value: string; label: string; icon: LucideIcon }> = [
  { value: "Lowboy", label: "Lowboy", icon: Layers },
  { value: "RGN", label: "RGN", icon: Container },
  { value: "Sprinter Van", label: "Sprinter", icon: Truck },
  { value: "Box Truck", label: "Box truck", icon: Package },
  { value: "Conestoga", label: "Conestoga", icon: Archive },
];

const LOCAL_EQUIPMENT: Array<{ value: string; label: string; icon: LucideIcon }> = [
  { value: "Flatbed", label: "Flatbed", icon: Layers },
  { value: "Trailer", label: "Trailer", icon: Container },
  { value: "Truck 26", label: "Truck 26", icon: Truck },
  { value: "Van", label: "Van", icon: Package },
];

const LOCAL_RATE_TYPES: Array<{ value: string; label: string; icon: LucideIcon }> = [
  { value: "Dedicated / Distribution", label: "Dedicated / Distribution", icon: Truck },
  { value: "LTL", label: "LTL", icon: Package },
  { value: "Airport Transfer", label: "Airport Transfer", icon: Plane },
  { value: "FTL", label: "FTL", icon: Truck },
];

const DRAYAGE_EQUIPMENT: Array<{ value: string; label: string; icon: LucideIcon }> = [
  { value: "Container 20'", label: "Container 20'", icon: Container },
  { value: "Container 40'", label: "Container 40'", icon: Container },
  { value: "HC", label: "HC", icon: Box },
  { value: "Flat Rack", label: "Flat rack", icon: Layers },
  { value: "OGG", label: "OGG", icon: Package },
];

const DRAYAGE_FLAGS = ["General Cargo", "Bonded", "Hazmat", "Reefer", "Overweight", "Residential", "Pre-pull", "Tri-axle"] as const;

const COMMODITIES: Array<{ value: string; label: string; icon: LucideIcon }> = [
  { value: "General Cargo", label: "General cargo", icon: Package },
  { value: "Hazmat", label: "Hazmat", icon: TriangleAlert },
  { value: "Hazmat Reefer", label: "Hazmat reefer", icon: Snowflake },
  { value: "Reefer", label: "Reefer", icon: Snowflake },
  { value: "Product", label: "Product", icon: Box },
];

const LOCAL_COMMODITIES: Array<{ value: string; label: string; icon: LucideIcon }> = [
  COMMODITIES[0],
  { value: "Bonded", label: "Bonded", icon: Shield },
  COMMODITIES[1],
];

const QUOTE_STATUSES = [
  "Quoted",
  "Awaiting a Response",
  "Pending Review",
  "Won",
  "Lost",
  "Cancelled",
] as const;

const PRICE_PENDING_STATUS = "Working On The Price";

const PACKAGING_TYPES: Array<{ value: string; label: string; icon: LucideIcon }> = [
  { value: "Pallet", label: "Pallet", icon: Layers },
  { value: "Boxes", label: "Boxes", icon: Box },
  { value: "Skids", label: "Skids", icon: Archive },
  { value: "Drums", label: "Drums", icon: Cylinder },
  { value: "Crates", label: "Crates", icon: Package },
];

const FIELD_CLASS =
  "w-full rounded-lg border border-quote-rule bg-quote-surface px-3 py-2.5 text-sm text-quote-ink outline-none transition-colors placeholder:text-quote-ink-3 focus:border-quote-ink focus:ring-2 focus:ring-quick-yellow/40";

const PRIMARY_BUTTON_CLASS =
  "quote-action inline-flex items-center justify-center gap-2 rounded-md bg-[var(--quote-action-bg,#141414)] px-6 py-3 text-sm font-semibold text-[var(--quote-action-fg,#f4f1e8)] transition hover:brightness-95 active:scale-[0.98] disabled:cursor-not-allowed disabled:bg-series-rule disabled:text-series-ink";

const SECONDARY_BUTTON_CLASS =
  "inline-flex items-center justify-center gap-2 rounded-md border border-quote-rule bg-quote-surface px-5 py-3 text-sm font-semibold text-quote-ink transition hover:border-quote-ink active:scale-[0.98]";

const LABEL_CLASS = "mb-1.5 block text-[11px] font-semibold uppercase tracking-[0.16em] text-[color:var(--quote-label,var(--quote-ink-2))]";

const STEPS = [
  { id: "contact", label: "General details" },
  { id: "route", label: "Route and service" },
  { id: "cargo", label: "Cargo specifications" },
] as const;

type QuoteStep = (typeof STEPS)[number]["id"];

interface LocationValue {
  state: string;
  city: string;
  zip: string;
  country: string;
  name: string;
  address: string;
}

interface QuoteFormState {
  clientCompanyName: string;
  companyQuery: string;
  customerFromCatalog: boolean;
  customerNotListed: boolean;
  assignedBdm: string;
  clientEmail: string;
  preparerEmail: string;
  emailSubject: string;
  clientPhonePrefix: string;
  clientPhone: string;
  origin: LocationValue;
  destination: LocationValue;
  portSide: "" | "pickup" | "delivery";
  serviceType: string;
  equipmentType: string;
  rateType: string;
  commodity: string;
  commodityFlags: string[];
  weightLb: string;
  lengthIn: string;
  widthIn: string;
  heightIn: string;
  packagingType: string;
  packagingQuantity: string;
  specialRequirements: string;
  costAmount: string;
  saleAmount: string;
  quoteStatus: string;
  serviceNumber: string;
  priceAvailable: boolean | null;
}

interface QuoteSummary {
  companyName: string;
  companyEmail: string;
  origin: string;
  destination: string;
  serviceType: string;
  equipmentType: string;
  commodity: string;
  weight: string;
  packaging: string;
  quantity: string;
  rateType: string;
  cost: string;
  saleValue: string;
  preparerEmail: string;
  quoteStatus: string;
}

const EMPTY_LOCATION: LocationValue = { state: "", city: "", zip: "", country: "", name: "", address: "" };

const EMPTY_FORM: QuoteFormState = {
  clientCompanyName: "",
  companyQuery: "",
  customerFromCatalog: false,
  customerNotListed: false,
  assignedBdm: "",
  clientEmail: "",
  preparerEmail: "",
  emailSubject: "",
  clientPhonePrefix: "",
  clientPhone: "",
  origin: EMPTY_LOCATION,
  destination: EMPTY_LOCATION,
  portSide: "",
  serviceType: "",
  equipmentType: "",
  rateType: "",
  commodity: "",
  commodityFlags: [],
  weightLb: "",
  lengthIn: "",
  widthIn: "",
  heightIn: "",
  packagingType: "",
  packagingQuantity: "",
  specialRequirements: "",
  costAmount: "",
  saleAmount: "",
  quoteStatus: "",
  serviceNumber: "",
  priceAvailable: null,
};

function isDrayageFlag(value: string): value is (typeof DRAYAGE_FLAGS)[number] {
  return (DRAYAGE_FLAGS as readonly string[]).includes(value);
}

function splitStoredPhone(value: string | null): { prefix: string; number: string } {
  const cleaned = (value || "").trim();
  if (!cleaned) return { prefix: "", number: "" };
  const match = cleaned.match(/^(\+\d+)\s+(.+)$/);
  if (!match) return { prefix: "", number: cleaned.replace(/\D/g, "") };
  const dial = match[1].slice(1);
  const country =
    PHONE_COUNTRIES.find((item) => item.dial === dial && item.iso === "US") ??
    PHONE_COUNTRIES.find((item) => item.dial === dial);
  return { prefix: country?.iso ?? "", number: match[2].replace(/\D/g, "") };
}

function locationFromQuote(
  state: string,
  city: string,
  zip: string,
  country: string | null,
  name: string | null,
  address: string | null,
): LocationValue {
  return {
    state: state || "",
    city: city || "",
    zip: zip || "",
    country: country || "",
    name: name || "",
    address: address || "",
  };
}

function formFromQuote(quote: FreightQuoteDetail): QuoteFormState {
  const phone = splitStoredPhone(quote.client_phone);
  const drayage = quote.service_type === "Drayage";
  const flags = drayage
    ? (quote.commodity || "")
        .split(",")
        .map((item) => item.trim())
        .filter(isDrayageFlag)
    : [];
  return {
    clientCompanyName: quote.client_company_name,
    companyQuery: quote.client_company_name,
    customerFromCatalog: !quote.customer_not_in_catalog,
    customerNotListed: quote.customer_not_in_catalog,
    assignedBdm: quote.customer_not_in_catalog ? quote.assigned_bdm || "" : "",
    clientEmail: quote.client_email || "",
    preparerEmail: quote.preparer_email || "",
    emailSubject: quote.email_subject || "",
    clientPhonePrefix: phone.prefix,
    clientPhone: phone.number,
    origin: locationFromQuote(
      quote.origin_state,
      quote.origin_city,
      quote.origin_zip,
      quote.origin_country,
      quote.origin_location_name,
      quote.origin_address,
    ),
    destination: locationFromQuote(
      quote.destination_state,
      quote.destination_city,
      quote.destination_zip,
      quote.destination_country,
      quote.destination_location_name,
      quote.destination_address,
    ),
    portSide: quote.drayage_port_side === "delivery" ? "delivery" : quote.drayage_port_side === "pickup" ? "pickup" : "",
    serviceType: quote.service_type,
    equipmentType: quote.equipment_type,
    rateType: quote.rate_type || "",
    commodity:
      drayage || (quote.service_type === "Local" && !LOCAL_COMMODITIES.some((item) => item.value === quote.commodity))
        ? ""
        : quote.commodity || "",
    commodityFlags: flags,
    weightLb: quote.weight_lb || "",
    lengthIn: quote.length_in || "",
    widthIn: quote.width_in || "",
    heightIn: quote.height_in || "",
    packagingType: quote.packaging_type,
    packagingQuantity: String(quote.packaging_quantity ?? ""),
    specialRequirements: quote.special_requirements || "",
    costAmount: quote.cost_amount || "",
    saleAmount: quote.sale_amount || "",
    quoteStatus: quote.quote_status || "",
    serviceNumber: quote.service_number || "",
    priceAvailable: drayage ? quote.price_confirmed : null,
  };
}

type PublicQuotePageProps = {
  variant?: "public" | "platform";
  layout?: "wizard" | "sheet";
  embedded?: boolean;
  editing?: FreightQuoteDetail | null;
  preparerEmails?: readonly string[];
  onSaved?: () => void;
  onCreateNew?: () => void;
};

const STEP_COPY: Record<QuoteStep, { title: string; subtitle: string }> = {
  contact: {
    title: "General details",
    subtitle: "Company, your email, and customer contact.",
  },
  route: {
    title: "Route and service",
    subtitle: "Service, pickup, delivery, and equipment.",
  },
  cargo: {
    title: "Cargo specifications",
    subtitle: "Commodity, weight, packaging, cost, and sale value.",
  },
};

function composePhone(prefixId: string, number: string): string {
  const dial = dialCode(prefixId);
  const national = number.trim();
  return dial && national ? `${dial} ${national}` : national;
}

function isPrefixedPhone(prefixId: string, number: string): boolean {
  const dial = dialCode(prefixId);
  const national = number.trim();
  if (!dial || !/^[0-9().\-\s]+$/.test(national)) return false;
  const nationalDigits = national.replace(/\D/g, "").length;
  const totalDigits = dial.replace(/\D/g, "").length + nationalDigits;
  return nationalDigits >= 4 && totalDigits >= 7 && totalDigits <= 15;
}

function formatDateTime(date: Date): string {
  return new Intl.DateTimeFormat("en-US", {
    dateStyle: "medium",
    timeStyle: "short",
  }).format(date);
}

function toOffsetIso(date: Date): string {
  const pad = (value: number) => String(value).padStart(2, "0");
  const offsetMinutes = -date.getTimezoneOffset();
  const sign = offsetMinutes >= 0 ? "+" : "-";
  const absolute = Math.abs(offsetMinutes);
  return (
    `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}` +
    `T${pad(date.getHours())}:${pad(date.getMinutes())}:${pad(date.getSeconds())}` +
    `${sign}${pad(Math.floor(absolute / 60))}:${pad(absolute % 60)}`
  );
}

function decimalOrNull(value: string): string | null {
  const trimmed = value.trim();
  return trimmed ? trimmed : null;
}

function isEmail(value: string): boolean {
  return /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(value.trim());
}

function isNamed(value: string, minLength: number): boolean {
  const length = value.trim().length;
  return length >= minLength && length <= 160;
}

function moneyInput(value: string): string {
  const cleaned = value.replace(/[^\d.]/g, "");
  const dot = cleaned.indexOf(".");
  const whole = (dot === -1 ? cleaned : cleaned.slice(0, dot)).slice(0, 8);
  if (dot === -1) return whole;
  return `${whole}.${cleaned.slice(dot + 1).replace(/\./g, "").slice(0, 2)}`;
}

function serviceFamily(service: string): "drayage" | "local" | "standard" {
  if (service === "Drayage") return "drayage";
  if (service === "Local") return "local";
  return "standard";
}

function locationForService(service: string, location: LocationValue, reset: boolean): LocationValue {
  if (reset) return EMPTY_LOCATION;
  if (service === "Local" && location.state && location.state !== "FL") return EMPTY_LOCATION;
  return location;
}

function equipmentAllowed(service: string, equipment: string): boolean {
  if (!equipment) return false;
  if (service === "Drayage") return DRAYAGE_EQUIPMENT.some((item) => item.value === equipment);
  if (service === "Local") return LOCAL_EQUIPMENT.some((item) => item.value === equipment);
  return [...PRIMARY_EQUIPMENT, ...MORE_EQUIPMENT].some((item) => item.value === equipment);
}

function isLocationComplete(location: LocationValue, drayage: boolean): boolean {
  if (!location.state || !location.city || !location.zip) return false;
  if (!drayage) return true;
  return Boolean(location.country && location.name && location.address);
}

function isPositiveDecimal(value: string): boolean {
  return /^\d+(\.\d{1,2})?$/.test(value.trim()) && Number(value) > 0;
}

function isPhoneReady(prefixId: string, number: string): boolean {
  if (!prefixId && !number.trim()) return true;
  return isPrefixedPhone(prefixId, number);
}

function areDimensionsReady(form: QuoteFormState): boolean {
  const dimensions = [form.lengthIn.trim(), form.widthIn.trim(), form.heightIn.trim()];
  const filled = dimensions.filter(Boolean);
  if (filled.length > 0 && filled.length < 3) return false;
  return filled.every((value) => isPositiveDecimal(value));
}

function isGeneralComplete(
  form: QuoteFormState,
  clientForm = false,
  preparerEmails: readonly string[] = [],
): boolean {
  const companyReady = clientForm
    ? isNamed(form.clientCompanyName, 2)
    : form.customerNotListed
      ? isNamed(form.clientCompanyName, 2) && Boolean(form.assignedBdm)
      : form.customerFromCatalog && isNamed(form.clientCompanyName, 2);
  const preparerReady = clientForm ? isEmail(form.preparerEmail) : preparerEmails.includes(form.preparerEmail);
  return companyReady && isEmail(form.clientEmail) && preparerReady && isPhoneReady(form.clientPhonePrefix, form.clientPhone);
}

function isInlandComplete(location: LocationValue): boolean {
  return Boolean(location.country && location.state && location.city && location.zip && location.address.trim());
}

function isSideComplete(form: QuoteFormState, side: "origin" | "destination"): boolean {
  const location = form[side];
  if (form.serviceType !== "Drayage") return isLocationComplete(location, false);
  if (form.portSide !== "pickup" && form.portSide !== "delivery") return false;
  const portHere =
    (form.portSide === "pickup" && side === "origin") || (form.portSide === "delivery" && side === "destination");
  return portHere ? isLocationComplete(location, true) : isInlandComplete(location);
}

function isRouteComplete(form: QuoteFormState): boolean {
  const rateReady = form.serviceType !== "Local" || Boolean(form.rateType);
  return (
    isSideComplete(form, "origin") &&
    isSideComplete(form, "destination") &&
    Boolean(form.serviceType && form.equipmentType) &&
    rateReady
  );
}

function priceIsPending(form: QuoteFormState): boolean {
  return form.serviceType === "Drayage" && form.priceAvailable === false;
}

function isCargoComplete(form: QuoteFormState, clientForm = false): boolean {
  const commodityReady = form.serviceType === "Drayage" || Boolean(form.commodity);
  if (clientForm) {
    return (
      commodityReady &&
      Boolean(form.packagingType) &&
      (form.serviceType === "Drayage"
        ? !form.weightLb.trim() || isPositiveDecimal(form.weightLb)
        : isPositiveDecimal(form.weightLb)) &&
      areDimensionsReady(form) &&
      /^\d+$/.test(form.packagingQuantity) &&
      Number(form.packagingQuantity) >= 1
    );
  }
  const awaitingPrice = priceIsPending(form);
  const priceChosen = form.serviceType !== "Drayage" || form.priceAvailable !== null;
  const costReady =
    form.serviceType === "Local" || awaitingPrice
      ? !form.costAmount.trim() || isPositiveDecimal(form.costAmount)
      : isPositiveDecimal(form.costAmount);
  const saleReady = awaitingPrice || isPositiveDecimal(form.saleAmount);
  const statusReady = awaitingPrice
    ? form.quoteStatus === PRICE_PENDING_STATUS
    : QUOTE_STATUSES.includes(form.quoteStatus as (typeof QUOTE_STATUSES)[number]);
  return (
    commodityReady &&
    priceChosen &&
    Boolean(form.packagingType) &&
    (form.serviceType === "Drayage"
      ? !form.weightLb.trim() || isPositiveDecimal(form.weightLb)
      : isPositiveDecimal(form.weightLb)) &&
    areDimensionsReady(form) &&
    /^\d+$/.test(form.packagingQuantity) &&
    Number(form.packagingQuantity) >= 1 &&
    costReady &&
    saleReady &&
    statusReady
  );
}

function equipmentLabel(value: string): string {
  return [...PRIMARY_EQUIPMENT, ...MORE_EQUIPMENT, ...DRAYAGE_EQUIPMENT, ...LOCAL_EQUIPMENT].find((item) => item.value === value)?.label ?? value;
}

function shortPlace(location: LocationValue): string | null {
  if (!location.city || !location.state) return null;
  return `${location.city}, ${location.state}`;
}

function placeWithZip(location: LocationValue): string | null {
  const place = shortPlace(location);
  if (!place) return null;
  return location.zip ? `${place} ${location.zip}` : place;
}

function buildSummary(form: QuoteFormState): QuoteSummary {
  return {
    companyName: form.clientCompanyName.trim(),
    companyEmail: form.clientEmail.trim(),
    origin: placeWithZip(form.origin) ?? "",
    destination: placeWithZip(form.destination) ?? "",
    serviceType: form.serviceType,
    equipmentType: equipmentLabel(form.equipmentType),
    commodity: form.serviceType === "Drayage" ? form.commodityFlags.join(", ") || "None" : form.commodity,
    weight: form.weightLb.trim() ? `${form.weightLb.trim()} lb` : "",
    packaging: form.packagingType,
    quantity: form.packagingQuantity,
    rateType: form.rateType,
    cost: form.costAmount.trim() ? `$${form.costAmount.trim()}` : "",
    saleValue: form.saleAmount.trim() ? `$${form.saleAmount.trim()}` : "",
    preparerEmail: form.preparerEmail.trim(),
    quoteStatus: form.quoteStatus,
  };
}

function useQuoteRequest({
  editing,
  onSaved,
  onCreateNew,
  sheet,
  clientForm,
  preparerEmails,
}: {
  editing: FreightQuoteDetail | null | undefined;
  onSaved?: () => void;
  onCreateNew?: () => void;
  sheet: boolean;
  clientForm: boolean;
  preparerEmails: readonly string[];
}) {
  const [form, setForm] = useState<QuoteFormState>(() => (editing ? formFromQuote(editing) : EMPTY_FORM));
  const [now, setNow] = useState<Date | null>(null);
  const [bdms, setBdms] = useState<string[]>([]);
  const [equipmentExpanded, setEquipmentExpanded] = useState(() =>
    Boolean(editing && MORE_EQUIPMENT.some((item) => item.value === editing.equipment_type)),
  );
  const [step, setStep] = useState<QuoteStep>("contact");
  const [submitting, setSubmitting] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);
  const [created, setCreated] = useState<{ quote_number: string; valid_until?: string } | null>(null);
  const [summary, setSummary] = useState<QuoteSummary | null>(null);
  const [copied, setCopied] = useState(false);
  const [draftKey, setDraftKey] = useState(0);

  const validUntil = now ? new Date(now.getTime() + 72 * 60 * 60 * 1000) : null;
  const drayage = form.serviceType === "Drayage";
  const local = form.serviceType === "Local";
  const ftl = form.serviceType === "FTL";
  const serviceSelected = Boolean(form.serviceType);
  const originComplete = isSideComplete(form, "origin");
  const destinationComplete = isSideComplete(form, "destination");
  const portPickup = drayage && form.portSide === "pickup";
  const portDelivery = drayage && form.portSide === "delivery";
  const routeComplete = isRouteComplete(form);
  const cargoComplete = isCargoComplete(form, clientForm);
  const contactComplete = isGeneralComplete(form, clientForm, preparerEmails);
  const quoteReady = routeComplete && cargoComplete && contactComplete;
  const submitLabel = editing ? "Save changes" : clientForm ? "Send request" : "Submit quote";
  const stepCopy = STEP_COPY[step];
  const moreSelected = MORE_EQUIPMENT.some((item) => item.value === form.equipmentType);

  useEffect(() => {
    const tick = () => setNow(new Date());
    tick();
    const timer = window.setInterval(tick, 1000);
    return () => window.clearInterval(timer);
  }, []);

  useEffect(() => {
    if (clientForm) return;
    let cancelled = false;
    apiListPublicQuoteBdms()
      .then((rows) => {
        if (!cancelled) setBdms(rows);
      })
      .catch(() => {
        if (!cancelled) setBdms([]);
      });
    return () => {
      cancelled = true;
    };
  }, [clientForm]);

  function updateLocation(side: "origin" | "destination", value: LocationValue) {
    setForm((current) => ({
      ...current,
      [side]: value,
    }));
  }

  async function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (submitting || !quoteReady || (!editing && !now)) return;
    const clientError = validateForm(form, clientForm, preparerEmails);
    if (clientError) {
      setFormError(clientError);
      return;
    }
    setSubmitting(true);
    setFormError(null);
    const phone = isPrefixedPhone(form.clientPhonePrefix, form.clientPhone)
      ? composePhone(form.clientPhonePrefix, form.clientPhone)
      : null;
    const route = {
        client_company_name: form.clientCompanyName.trim(),
        client_email: form.clientEmail.trim(),
        preparer_email: form.preparerEmail.trim(),
        client_phone: phone,
        origin_state: form.origin.state,
        origin_city: form.origin.city,
        origin_zip: form.origin.zip,
        origin_country: drayage ? form.origin.country : null,
        origin_location_name: portPickup ? form.origin.name : null,
        origin_address: drayage ? form.origin.address : null,
        destination_state: form.destination.state,
        destination_city: form.destination.city,
        destination_zip: form.destination.zip,
        destination_country: drayage ? form.destination.country : null,
        destination_location_name: portDelivery ? form.destination.name : null,
        destination_address: drayage ? form.destination.address : null,
        drayage_port_side: drayage ? form.portSide : null,
        service_type: form.serviceType,
        equipment_type: form.equipmentType,
        rate_type: local ? form.rateType : null,
        commodity: drayage ? form.commodityFlags.join(", ") || null : form.commodity,
        weight_lb: form.serviceType === "Drayage" && !form.weightLb.trim() ? null : form.weightLb.trim(),
        length_in: decimalOrNull(form.lengthIn),
        width_in: decimalOrNull(form.widthIn),
        height_in: decimalOrNull(form.heightIn),
        packaging_type: form.packagingType,
        packaging_quantity: Number(form.packagingQuantity),
        special_requirements: form.specialRequirements.trim() || null,
    };
    try {
      const result = clientForm
        ? await apiSubmitClientQuoteRequest(route)
        : editing
          ? await apiUpdateFreightQuote(editing.quote_number, {
              ...route,
              issued_at: editing.issued_at,
              email_subject: form.emailSubject.trim() || null,
              customer_not_in_catalog: form.customerNotListed,
              assigned_bdm: form.customerNotListed ? form.assignedBdm : null,
              cost_amount:
                (form.serviceType === "Local" || priceIsPending(form)) && !form.costAmount.trim()
                  ? null
                  : form.costAmount.trim(),
              sale_amount: priceIsPending(form) ? null : form.saleAmount.trim(),
              quote_status: form.quoteStatus,
              service_number:
                form.quoteStatus === "Won" ? form.serviceNumber.trim() : form.serviceNumber.trim() || null,
              price_confirmed: drayage ? form.priceAvailable : null,
            })
          : await apiSubmitPublicQuote({
              ...route,
              issued_at: toOffsetIso(new Date()),
              email_subject: form.emailSubject.trim() || null,
              customer_not_in_catalog: form.customerNotListed,
              assigned_bdm: form.customerNotListed ? form.assignedBdm : null,
              cost_amount:
                (form.serviceType === "Local" || priceIsPending(form)) && !form.costAmount.trim()
                  ? null
                  : form.costAmount.trim(),
              sale_amount: priceIsPending(form) ? null : form.saleAmount.trim(),
              quote_status: form.quoteStatus,
              service_number:
                form.quoteStatus === "Won" ? form.serviceNumber.trim() : form.serviceNumber.trim() || null,
              price_confirmed: drayage ? form.priceAvailable : null,
            });
      if (sheet) {
        onSaved?.();
        return;
      }
      setSummary(buildSummary(form));
      setCreated(result);
      onSaved?.();
    } catch (error: unknown) {
      setFormError(error instanceof Error ? error.message : "The quote could not be saved.");
    } finally {
      setSubmitting(false);
    }
  }

  function resetForm() {
    setForm(EMPTY_FORM);
    setCreated(null);
    setSummary(null);
    setCopied(false);
    setFormError(null);
    setEquipmentExpanded(false);
    setStep("contact");
    setDraftKey((key) => key + 1);
    onCreateNew?.();
    window.scrollTo({ top: 0, behavior: "smooth" });
    document.querySelector("main")?.scrollTo({ top: 0, behavior: "smooth" });
  }

  function clearSection() {
    setFormError(null);
    if (step === "contact") {
      setForm((current) => ({
        ...current,
        clientCompanyName: "",
        companyQuery: "",
        customerFromCatalog: false,
        customerNotListed: false,
        assignedBdm: "",
        clientEmail: "",
        preparerEmail: "",
        emailSubject: "",
        clientPhonePrefix: "",
        clientPhone: "",
      }));
    } else if (step === "route") {
      setEquipmentExpanded(false);
      setForm((current) => ({
        ...current,
        origin: EMPTY_LOCATION,
        destination: EMPTY_LOCATION,
        portSide: "",
        serviceType: "",
        equipmentType: "",
        rateType: "",
        priceAvailable: null,
        quoteStatus: current.quoteStatus === PRICE_PENDING_STATUS ? "" : current.quoteStatus,
      }));
    } else {
      setForm((current) => ({
        ...current,
        commodity: "",
        commodityFlags: [],
        weightLb: "",
        lengthIn: "",
        widthIn: "",
        heightIn: "",
        packagingType: "",
        packagingQuantity: "",
        specialRequirements: "",
        costAmount: "",
        saleAmount: "",
        quoteStatus: "",
        priceAvailable: null,
      }));
    }
    setDraftKey((key) => key + 1);
  }

  async function copyQuoteNumber() {
    if (!created) return;
    try {
      await navigator.clipboard.writeText(created.quote_number);
      setCopied(true);
    } catch {
      setCopied(false);
    }
  }

  function continueStep() {
    setFormError(null);
    if (step === "contact" && contactComplete) setStep("route");
    else if (step === "route" && routeComplete) setStep("cargo");
  }

  function previousStep() {
    setFormError(null);
    if (step === "route") setStep("contact");
    else if (step === "cargo") setStep("route");
  }
  return {
    form,
    setForm,
    now,
    bdms,
    equipmentExpanded,
    setEquipmentExpanded,
    step,
    submitting,
    formError,
    created,
    summary,
    copied,
    draftKey,
    validUntil,
    drayage,
    local,
    ftl,
    serviceSelected,
    originComplete,
    destinationComplete,
    portPickup,
    portDelivery,
    routeComplete,
    cargoComplete,
    contactComplete,
    quoteReady,
    submitLabel,
    stepCopy,
    moreSelected,
    updateLocation,
    onSubmit,
    resetForm,
    clearSection,
    copyQuoteNumber,
    continueStep,
    previousStep,
  };
}

export default function PublicQuotePage({
  variant = "public",
  layout = "wizard",
  embedded = false,
  editing = null,
  preparerEmails = [],
  onSaved,
  onCreateNew,
}: PublicQuotePageProps) {
  const { t } = useTranslation();
  const platform = variant === "platform";
  const cabina = !platform;
  const studio = platform && layout !== "sheet";
  const sheet = layout === "sheet";
  const {
    form,
    setForm,
    now,
    bdms,
    equipmentExpanded,
    setEquipmentExpanded,
    step,
    submitting,
    formError,
    created,
    summary,
    copied,
    draftKey,
    validUntil,
    drayage,
    local,
    ftl,
    serviceSelected,
    originComplete,
    destinationComplete,
    portPickup,
    portDelivery,
    routeComplete,
    cargoComplete,
    contactComplete,
    quoteReady,
    submitLabel,
    stepCopy,
    moreSelected,
    updateLocation,
    onSubmit,
    resetForm,
    clearSection,
    copyQuoteNumber,
    continueStep,
    previousStep,
  } = useQuoteRequest({
    editing,
    onSaved,
    onCreateNew,
    sheet,
    clientForm: !platform,
    preparerEmails,
  });

  return (
    <div
      data-quote-skin={studio ? "platform" : cabina ? "cabina" : undefined}
      className={
        platform
          ? "relative text-quote-ink"
          : embedded
            ? "relative px-6 py-16 font-plex text-grafito-d1 min-[961px]:px-8"
            : "qct-public relative min-h-screen overflow-hidden bg-grafito-ink px-6 py-28 font-plex text-grafito-d1 min-[961px]:px-8"
      }
    >
      <div className={platform ? "relative" : "relative mx-auto w-full max-w-[1280px]"}>
        {sheet || cabina || studio ? null : (
          <div className="flex flex-col gap-6 sm:flex-row sm:items-start sm:justify-between">
            <p className="text-[11px] font-semibold uppercase tracking-[0.18em] text-quote-mid">
              {platform ? (editing ? `Editing ${editing.quote_number}` : "New quote") : "QUICK QUOTES"}
            </p>
            <StepNav
              current={step}
              contactComplete={contactComplete}
              routeComplete={routeComplete}
              cargoComplete={cargoComplete}
            />
          </div>
        )}

        {created && summary ? (
          <SuccessCard
            created={created}
            summary={summary}
            copied={copied}
            updated={Boolean(editing)}
            platform={platform}
            onCopy={copyQuoteNumber}
            onReset={resetForm}
          />
        ) : (
          <>
            {sheet || cabina || studio ? null : (
              <div className="mt-8 max-w-xl">
                <h1 className="font-serif text-4xl font-normal tracking-tight text-quote-ink sm:text-5xl">
                  {stepCopy.title}
                </h1>
                <p className="mt-3 text-base text-quote-ink-2">{stepCopy.subtitle}</p>
              </div>
            )}

            <form onSubmit={onSubmit} noValidate className={sheet ? "mt-4 grid gap-6" : cabina || studio ? "grid items-start gap-10 min-[1101px]:grid-cols-[minmax(0,1.14fr)_minmax(260px,0.86fr)]" : "mt-8 grid items-start gap-6 lg:grid-cols-[minmax(0,1fr)_300px]"}>
              {cabina || studio ? (
                <div className="min-w-0 min-[1101px]:order-2">
                  {embedded ? (
                    <div data-dot-anchor data-word={t("landing.chrome.quoteWord")} aria-hidden className="h-[clamp(84px,10vw,124px)] w-full" />
                  ) : null}
                  {cabina ? (
                    <>
                      <h2 id="quote-title" className="text-[clamp(26px,2.6vw,36px)] font-semibold leading-[1.15] tracking-[-0.02em]">{t("landing.chrome.quoteTitle")}</h2>
                      <p className="mt-3 text-[16.5px] text-grafito-d2">{t("landing.chrome.quoteLead")}</p>
                    </>
                  ) : (
                    <h2 id="quote-title" className="text-[22px] font-semibold tracking-[-0.02em] text-cabina-t1">
                      {editing ? `Editing ${editing.quote_number}` : "New Quote"}
                    </h2>
                  )}
                  <StepNav
                    stacked
                    current={step}
                    contactComplete={contactComplete}
                    routeComplete={routeComplete}
                    cargoComplete={cargoComplete}
                  />
                  <div className="mt-4">
                    <RequestPanel
                      form={form}
                      currentStep={step}
                      quoteReady={step === "cargo" && quoteReady}
                      submitting={submitting}
                      canSubmit={(Boolean(editing) || Boolean(now)) && step === "cargo" && quoteReady}
                      submitLabel={submitLabel}
                    />
                  </div>
                </div>
              ) : null}
              <div className={cabina ? "relative z-[1] min-w-0 space-y-5 rounded-[18px] border border-grafito-line bg-grafito-ink2 p-5 min-[1101px]:order-1 sm:p-6" : studio ? "relative z-[1] min-w-0 space-y-5 rounded-xl border border-cabina-b1 bg-cabina-s1 p-5 shadow-card min-[1101px]:order-1 sm:p-6" : "space-y-5"}>
                <Reveal key={`${step}-${draftKey}`}>
                  {sheet || step === "contact" ? (
                    <section className="rounded-xl border border-quote-rule bg-quote-surface p-5 shadow-[0_12px_40px_rgba(28,27,25,0.08)] sm:p-6">
                      <h2 className="font-serif text-2xl font-normal text-quote-ink">General details</h2>
                      <p className="mt-1 text-sm text-quote-ink-2">Customer contact for this quote.</p>
                      <fieldset className={cabina || studio ? "mt-6 grid gap-4 sm:grid-cols-2" : "mt-6 max-w-xl space-y-4"}>
                        <legend className={LABEL_CLASS}>Customer contact</legend>
                        <CompanyNameField
                          catalog={platform}
                          query={form.companyQuery}
                          selectedName={form.customerFromCatalog ? form.clientCompanyName : ""}
                          notListed={form.customerNotListed}
                          companyName={form.clientCompanyName}
                          assignedBdm={form.assignedBdm}
                          bdms={bdms}
                          onQueryChange={(value) =>
                            setForm((current) => ({
                              ...current,
                              companyQuery: value,
                              customerFromCatalog: false,
                              clientCompanyName: current.customerNotListed ? value : "",
                            }))
                          }
                          onSelect={(customer) =>
                            setForm((current) => ({
                              ...current,
                              companyQuery: customer.name_customer,
                              clientCompanyName: customer.name_customer,
                              customerFromCatalog: true,
                              customerNotListed: false,
                              assignedBdm: "",
                            }))
                          }
                          onNotListedChange={(checked) =>
                            setForm((current) => ({
                              ...current,
                              customerNotListed: checked,
                              customerFromCatalog: false,
                              clientCompanyName: checked ? current.companyQuery : "",
                              assignedBdm: checked ? current.assignedBdm : "",
                            }))
                          }
                          onCompanyNameChange={(value) =>
                            setForm((current) => ({
                              ...current,
                              companyQuery: value,
                              clientCompanyName: value,
                            }))
                          }
                          onAssignedBdmChange={(value) => setForm((current) => ({ ...current, assignedBdm: value }))}
                        />
                        <TextField
                          id="client-email"
                          label="Company email"
                          type="email"
                          value={form.clientEmail}
                          autoComplete="email"
                          onChange={(value) => setForm((current) => ({ ...current, clientEmail: value }))}
                        />
                        {platform ? (
                          <>
                          <div>
                            <label className={LABEL_CLASS} htmlFor="preparer-email">
                              Your email
                              <span className="text-quote-neg"> *</span>
                            </label>
                            <select
                              id="preparer-email"
                              value={form.preparerEmail}
                              className={FIELD_CLASS}
                              onChange={(event) => setForm((current) => ({ ...current, preparerEmail: event.target.value }))}
                            >
                              <option value="">Select your email</option>
                              {preparerEmails.map((email) => (
                                <option key={email} value={email}>
                                  {email}
                                </option>
                              ))}
                            </select>
                            <p className="mt-1.5 text-xs text-quote-ink-3">Email of the person completing this quote.</p>
                          </div>
                          <TextField
                            id="email-subject"
                            label="Subject"
                            value={form.emailSubject}
                            required={false}
                            maxLength={180}
                            placeholder="Subject of the notification email"
                            onChange={(value) => setForm((current) => ({ ...current, emailSubject: value }))}
                          />
                          <p className="-mt-2 text-xs text-quote-ink-3">
                            Optional. Used as the email subject and to find the quote in the list.
                          </p>
                          </>
                        ) : (
                          <div>
                            <TextField
                              id="preparer-email"
                              label="Your email"
                              type="email"
                              value={form.preparerEmail}
                              autoComplete="email"
                              onChange={(value) => setForm((current) => ({ ...current, preparerEmail: value }))}
                            />
                            <p className="mt-1.5 text-xs text-quote-ink-3">Email of the person completing this quote.</p>
                          </div>
                        )}
                        <PhoneField
                          idPrefix="client"
                          prefix={form.clientPhonePrefix}
                          number={form.clientPhone}
                          required={false}
                          onPrefixChange={(value) =>
                            setForm((current) => ({
                              ...current,
                              clientPhonePrefix: value,
                              clientPhone: value ? current.clientPhone : "",
                            }))
                          }
                          onNumberChange={(value) =>
                            setForm((current) => ({ ...current, clientPhone: value.replace(/\D/g, "") }))
                          }
                        />
                      </fieldset>
                      {platform ? (
                      <div className="mt-5 grid gap-3 rounded-lg border border-quote-rule-soft bg-quote-paper px-4 py-3 text-sm text-quote-ink sm:grid-cols-2">
                        <p>
                          <span className="block text-[11px] font-semibold uppercase tracking-[0.16em] text-quote-ink-3">
                            Issue date
                          </span>
                          {now ? formatDateTime(now) : "—"}
                        </p>
                        <p>
                          <span className="block text-[11px] font-semibold uppercase tracking-[0.16em] text-quote-ink-3">
                            Valid for 72 hours
                          </span>
                          {validUntil ? formatDateTime(validUntil) : "—"}
                        </p>
                      </div>
                      ) : null}
                      {sheet ? null : (
                        <StepControls onClear={clearSection} showContinue continueDisabled={!contactComplete} onContinue={continueStep} />
                      )}
                    </section>
                  ) : null}

                  {sheet || step === "route" ? (
                    <section className="rounded-xl border border-quote-rule bg-quote-surface p-5 shadow-[0_12px_40px_rgba(28,27,25,0.08)] sm:p-6">
                      <h2 className="font-serif text-2xl font-normal text-quote-ink">Route and service</h2>
                      <p className="mt-1 text-sm text-quote-ink-2">Service first, then pickup and delivery.</p>
                      <div className="mt-6">
                        <p className={LABEL_CLASS}>Service</p>
                        <div className="flex flex-wrap gap-2">
                          {SERVICE_TYPES.map((item) => (
                            <ChipButton
                              key={item.value}
                              icon={item.icon}
                              label={item.label}
                              selected={form.serviceType === item.value}
                              onClick={() =>
                                setForm((current) => {
                                  const nextFamily = serviceFamily(item.value);
                                  const currentFamily = serviceFamily(current.serviceType);
                                  const drayageBoundary = (nextFamily === "drayage") !== (currentFamily === "drayage");
                                  return {
                                    ...current,
                                    serviceType: item.value,
                                    equipmentType: equipmentAllowed(item.value, current.equipmentType)
                                      ? current.equipmentType
                                      : "",
                                    rateType: item.value === "Local" ? current.rateType : "",
                                    priceAvailable: item.value === "Drayage" ? current.priceAvailable : null,
                                    quoteStatus:
                                      item.value !== "Drayage" && current.quoteStatus === PRICE_PENDING_STATUS
                                        ? ""
                                        : current.quoteStatus,
                                    commodity:
                                      drayageBoundary ||
                                      (item.value !== "Local" && current.commodity === "Bonded") ||
                                      (item.value === "Local" &&
                                        !LOCAL_COMMODITIES.some((option) => option.value === current.commodity))
                                        ? ""
                                        : current.commodity,
                                    commodityFlags: drayageBoundary ? [] : current.commodityFlags,
                                    portSide: drayageBoundary ? "" : current.portSide,
                                    origin: locationForService(item.value, current.origin, drayageBoundary),
                                    destination: locationForService(item.value, current.destination, drayageBoundary),
                                  };
                                })
                              }
                            />
                          ))}
                        </div>
                      </div>
                      {drayage ? (
                        <div className="mt-6">
                          <p className={LABEL_CLASS}>Where is the port?</p>
                          <div className="flex flex-wrap gap-2">
                            <ChipButton
                              icon={MapPin}
                              label="Pickup"
                              selected={form.portSide === "pickup"}
                              onClick={() =>
                                setForm((current) =>
                                  current.portSide === "pickup"
                                    ? current
                                    : {
                                        ...current,
                                        portSide: "pickup",
                                        origin: EMPTY_LOCATION,
                                        destination: EMPTY_LOCATION,
                                      },
                                )
                              }
                            />
                            <ChipButton
                              icon={MapPin}
                              label="Delivery"
                              selected={form.portSide === "delivery"}
                              onClick={() =>
                                setForm((current) =>
                                  current.portSide === "delivery"
                                    ? current
                                    : {
                                        ...current,
                                        portSide: "delivery",
                                        origin: EMPTY_LOCATION,
                                        destination: EMPTY_LOCATION,
                                      },
                                )
                              }
                            />
                          </div>
                        </div>
                      ) : null}
                      {serviceSelected && (!drayage || form.portSide) ? (
                        <Reveal>
                          <div className="mt-6 grid gap-5 lg:grid-cols-[1fr_auto_1fr] lg:items-start">
                            {portPickup ? (
                              <PortLocationField
                                title="Pickup"
                                idPrefix="origin"
                                value={form.origin}
                                onChange={(value) => updateLocation("origin", value)}
                              />
                            ) : drayage ? (
                              <InlandLocationField
                                title="Pickup"
                                idPrefix="origin"
                                value={form.origin}
                                onChange={(value) => updateLocation("origin", value)}
                              />
                            ) : ftl ? (
                              <FtlLocationField
                                title="Pickup"
                                idPrefix="origin"
                                value={form.origin}
                                onChange={(value) => updateLocation("origin", value)}
                              />
                            ) : (
                              <ZipLocationField
                                key={local ? "origin-fl" : "origin"}
                                title="Pickup"
                                idPrefix="origin"
                                stateCode={local ? "FL" : undefined}
                                value={form.origin}
                                onChange={(value) => updateLocation("origin", value)}
                              />
                            )}
                            <ArrowRight className="mx-auto hidden h-5 w-5 text-quote-ink-3 lg:mt-10 lg:block" aria-hidden="true" />
                            {drayage || originComplete ? (
                              portDelivery ? (
                                <PortLocationField
                                  title="Delivery"
                                  idPrefix="destination"
                                  value={form.destination}
                                  onChange={(value) => updateLocation("destination", value)}
                                />
                              ) : drayage ? (
                                <InlandLocationField
                                  title="Delivery"
                                  idPrefix="destination"
                                  value={form.destination}
                                  onChange={(value) => updateLocation("destination", value)}
                                />
                              ) : ftl ? (
                                <FtlLocationField
                                  title="Delivery"
                                  idPrefix="destination"
                                  value={form.destination}
                                  onChange={(value) => updateLocation("destination", value)}
                                />
                              ) : (
                                <ZipLocationField
                                  key={local ? "destination-fl" : "destination"}
                                  title="Delivery"
                                  idPrefix="destination"
                                  stateCode={local ? "FL" : undefined}
                                  value={form.destination}
                                  onChange={(value) => updateLocation("destination", value)}
                                />
                              )
                            ) : (
                              <div className="flex min-h-28 items-center rounded-xl border border-dashed border-quote-rule px-4 text-sm text-quote-ink-3">
                                Delivery opens after pickup is set.
                              </div>
                            )}
                          </div>
                        </Reveal>
                      ) : null}
                      {destinationComplete ? (
                        <Reveal>
                          <div className="mt-6">
                            <p className={LABEL_CLASS}>Equipment</p>
                            <div className="grid grid-cols-2 gap-3 sm:grid-cols-5">
                              {(drayage ? DRAYAGE_EQUIPMENT : local ? LOCAL_EQUIPMENT : PRIMARY_EQUIPMENT).map((item) => (
                                <OptionButton
                                  key={item.value}
                                  icon={item.icon}
                                  label={item.label}
                                  selected={form.equipmentType === item.value}
                                  onClick={() => setForm((current) => ({ ...current, equipmentType: item.value }))}
                                />
                              ))}
                              {drayage || local ? null : (
                                <OptionButton
                                  icon={MoreHorizontal}
                                  label="More"
                                  selected={equipmentExpanded || moreSelected}
                                  onClick={() => setEquipmentExpanded((open) => !open)}
                                />
                              )}
                            </div>
                            {!drayage && !local && (equipmentExpanded || moreSelected) ? (
                              <div className="mt-3 grid grid-cols-2 gap-3 sm:grid-cols-5">
                                {MORE_EQUIPMENT.map((item) => (
                                  <OptionButton
                                    key={item.value}
                                    icon={item.icon}
                                    label={item.label}
                                    selected={form.equipmentType === item.value}
                                    onClick={() => setForm((current) => ({ ...current, equipmentType: item.value }))}
                                  />
                                ))}
                              </div>
                            ) : null}
                          </div>
                          {local && form.equipmentType ? (
                            <div className="mt-6">
                              <p className={LABEL_CLASS}>Rate type</p>
                              <div className="flex flex-wrap gap-2">
                                {LOCAL_RATE_TYPES.map((item) => (
                                  <ChipButton
                                    key={item.value}
                                    icon={item.icon}
                                    label={item.label}
                                    selected={form.rateType === item.value}
                                    onClick={() => setForm((current) => ({ ...current, rateType: item.value }))}
                                  />
                                ))}
                              </div>
                            </div>
                          ) : null}
                        </Reveal>
                      ) : null}
                      {sheet ? null : (
                        <StepControls
                          onClear={clearSection}
                          showPrevious
                          onPrevious={previousStep}
                          showContinue
                          continueDisabled={!routeComplete}
                          onContinue={continueStep}
                        />
                      )}
                    </section>
                  ) : null}

                  {sheet || step === "cargo" ? (
                    <section className="rounded-xl border border-quote-rule bg-quote-surface p-5 shadow-[0_12px_40px_rgba(28,27,25,0.08)] sm:p-6">
                      <h2 className="font-serif text-2xl font-normal text-quote-ink">Cargo specifications</h2>
                      <p className="mt-1 text-sm text-quote-ink-2">Commodity, weight, packaging, cost, and sale value.</p>
                      <div className="mt-6">
                      <p className={LABEL_CLASS}>Commodity</p>
                      {drayage ? (
                        <>
                          <p className="mb-3 text-sm text-quote-ink-2">Select one, several, or leave them all blank.</p>
                          <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
                            {DRAYAGE_FLAGS.map((flag) => (
                              <OptionButton
                                key={flag}
                                icon={flag === "Hazmat" ? TriangleAlert : flag === "Reefer" ? Snowflake : Package}
                                label={flag}
                                selected={form.commodityFlags.includes(flag)}
                                onClick={() =>
                                  setForm((current) => ({
                                    ...current,
                                    commodityFlags: current.commodityFlags.includes(flag)
                                      ? current.commodityFlags.filter((item) => item !== flag)
                                      : [...current.commodityFlags, flag],
                                  }))
                                }
                              />
                            ))}
                          </div>
                        </>
                      ) : (
                      <div className={`grid grid-cols-2 gap-3 ${local ? "sm:grid-cols-3" : "sm:grid-cols-5"}`}>
                        {(local ? LOCAL_COMMODITIES : COMMODITIES).map((item) => (
                          <OptionButton
                            key={item.value}
                            icon={item.icon}
                            label={item.label}
                            selected={form.commodity === item.value}
                            onClick={() => setForm((current) => ({ ...current, commodity: item.value }))}
                          />
                        ))}
                      </div>
                      )}
                      <div className="mt-5 max-w-xs">
                        <TextField
                          id="weight-lb"
                          label="Weight (lb)"
                          required={!drayage}
                          value={form.weightLb}
                          inputMode="decimal"
                          onChange={(value) => setForm((current) => ({ ...current, weightLb: value }))}
                        />
                      </div>
                      <div className="mt-5">
                        <p className={LABEL_CLASS}>Dimensions, inches</p>
                        <div className="grid gap-3 sm:grid-cols-3">
                          <TextField
                            id="length-in"
                            label="Length"
                            value={form.lengthIn}
                            inputMode="decimal"
                            required={false}
                            onChange={(value) => setForm((current) => ({ ...current, lengthIn: value }))}
                          />
                          <TextField
                            id="width-in"
                            label="Width"
                            value={form.widthIn}
                            inputMode="decimal"
                            required={false}
                            onChange={(value) => setForm((current) => ({ ...current, widthIn: value }))}
                          />
                          <TextField
                            id="height-in"
                            label="Height"
                            value={form.heightIn}
                            inputMode="decimal"
                            required={false}
                            onChange={(value) => setForm((current) => ({ ...current, heightIn: value }))}
                          />
                        </div>
                      </div>
                      <div className="mt-5">
                        <p className={LABEL_CLASS}>Packaging</p>
                        <div className="grid grid-cols-2 gap-3 sm:grid-cols-5">
                          {PACKAGING_TYPES.map((item) => (
                            <OptionButton
                              key={item.value}
                              icon={item.icon}
                              label={item.label}
                              selected={form.packagingType === item.value}
                              onClick={() => setForm((current) => ({ ...current, packagingType: item.value }))}
                            />
                          ))}
                        </div>
                        <div className="mt-4 max-w-xs">
                          <TextField
                            id="packaging-quantity"
                            label="Quantity"
                            value={form.packagingQuantity}
                            inputMode="numeric"
                            onChange={(value) =>
                              setForm((current) => ({
                                ...current,
                                packagingQuantity: value.replace(/\D/g, ""),
                              }))
                            }
                          />
                        </div>
                      </div>
                      {platform && drayage ? (
                        <div className="mt-5">
                          <p className={LABEL_CLASS}>
                            Price available?
                            <span className="text-quote-neg"> *</span>
                          </p>
                          <div className="flex flex-wrap gap-2">
                            <ChipButton
                              icon={Check}
                              label="Yes"
                              selected={form.priceAvailable === true}
                              onClick={() =>
                                setForm((current) => ({
                                  ...current,
                                  priceAvailable: true,
                                  quoteStatus:
                                    current.quoteStatus === PRICE_PENDING_STATUS ? "" : current.quoteStatus,
                                }))
                              }
                            />
                            <ChipButton
                              icon={Eraser}
                              label="No"
                              selected={form.priceAvailable === false}
                              onClick={() =>
                                setForm((current) => ({
                                  ...current,
                                  priceAvailable: false,
                                  saleAmount: "",
                                  quoteStatus: PRICE_PENDING_STATUS,
                                }))
                              }
                            />
                          </div>
                          {form.priceAvailable === false ? (
                            <p className="mt-1.5 text-xs text-quote-ink-3">
                              Sale value can stay empty. The status stays Working On The Price until a sale value is assigned.
                            </p>
                          ) : null}
                        </div>
                      ) : null}
                      {platform ? (
                      <div className="mt-5 grid gap-4 sm:grid-cols-2">
                        <div>
                          <TextField
                            id="cost-amount"
                            label="Cost"
                            required={!local && !priceIsPending(form)}
                            value={form.costAmount}
                            inputMode="decimal"
                            onChange={(value) => setForm((current) => ({ ...current, costAmount: moneyInput(value) }))}
                          />
                          {local || priceIsPending(form) ? (
                            <p className="mt-1.5 text-xs text-quote-ink-3">
                              {local ? "Optional for Local." : "Optional until the price is available."}
                            </p>
                          ) : null}
                        </div>
                        <TextField
                          id="sale-amount"
                          label="Sale value"
                          required={!priceIsPending(form)}
                          readOnly={priceIsPending(form)}
                          value={form.saleAmount}
                          inputMode="decimal"
                          onChange={(value) => setForm((current) => ({ ...current, saleAmount: moneyInput(value) }))}
                        />
                      </div>
                      ) : null}
                      <div className="mt-5">
                        <label className={LABEL_CLASS} htmlFor="special-requirements">
                          Special requirements
                        </label>
                        <textarea
                          id="special-requirements"
                          value={form.specialRequirements}
                          maxLength={2000}
                          rows={3}
                          className={FIELD_CLASS}
                          onChange={(event) =>
                            setForm((current) => ({ ...current, specialRequirements: event.target.value }))
                          }
                        />
                      </div>
                      {platform ? (
                      <div className="mt-5 grid gap-5 sm:grid-cols-2">
                        <div className="max-w-sm">
                          <label className={LABEL_CLASS} htmlFor="quote-status">
                            Quote status
                            <span className="text-quote-neg"> *</span>
                          </label>
                          <select
                            id="quote-status"
                            value={form.quoteStatus}
                            disabled={drayage && (form.priceAvailable !== true || !isPositiveDecimal(form.saleAmount))}
                            className={FIELD_CLASS}
                            onChange={(event) =>
                              setForm((current) => ({ ...current, quoteStatus: event.target.value }))
                            }
                          >
                            <option value="">{priceIsPending(form) ? PRICE_PENDING_STATUS : "Select a status"}</option>
                            {priceIsPending(form) ? (
                              <option value={PRICE_PENDING_STATUS}>{PRICE_PENDING_STATUS}</option>
                            ) : null}
                            {QUOTE_STATUSES.map((status) => (
                              <option key={status} value={status}>
                                {status}
                              </option>
                            ))}
                          </select>
                        </div>
                        {form.quoteStatus === "Won" ? (
                          <TextField
                            id="service-number"
                            label="Service number (Primus BOL / QuickApp)"
                            required
                            value={form.serviceNumber}
                            onChange={(value) => setForm((current) => ({ ...current, serviceNumber: value }))}
                          />
                        ) : null}
                      </div>
                      ) : null}
                      </div>
                      <StepControls
                        onClear={clearSection}
                        showClear={!sheet}
                        showPrevious={!sheet}
                        onPrevious={previousStep}
                        showSubmit
                        submitDisabled={!quoteReady || submitting || (!editing && !now)}
                        submitting={submitting}
                        submitLabel={sheet ? "Confirm changes" : submitLabel}
                      />
                    </section>
                  ) : null}
                </Reveal>

                {formError ? (
                  <p className="rounded-lg border border-quote-neg bg-quote-neg-bg px-4 py-3 text-sm text-quote-neg" role="alert">
                    {formError}
                  </p>
                ) : null}
              </div>

              {sheet || cabina || studio ? null : (
                <RequestPanel
                  form={form}
                  currentStep={step}
                  quoteReady={step === "cargo" && quoteReady}
                  submitting={submitting}
                  canSubmit={(Boolean(editing) || Boolean(now)) && step === "cargo" && quoteReady}
                  submitLabel={submitLabel}
                />
              )}
            </form>
          </>
        )}
      </div>
    </div>
  );
}

function validateForm(
  form: QuoteFormState,
  clientForm = false,
  preparerEmails: readonly string[] = [],
): string | null {
  if (form.serviceType === "Drayage" && form.portSide !== "pickup" && form.portSide !== "delivery") {
    return "Select whether the port is pickup or delivery.";
  }
  if (!isSideComplete(form, "origin")) {
    return form.portSide === "pickup" ? "Select the pickup port." : "Complete the pickup location.";
  }
  if (!isSideComplete(form, "destination")) {
    return form.portSide === "delivery" ? "Select the delivery port." : "Complete the delivery location.";
  }
  if (!form.serviceType || !form.equipmentType) return "Select the service and equipment.";
  if (form.serviceType !== "Drayage" && !form.commodity) return "Select the commodity.";
  if (!form.packagingType) return "Select the packaging.";
  if (form.serviceType !== "Drayage" && !isPositiveDecimal(form.weightLb)) return "Enter the total weight in pounds.";
  if (form.serviceType === "Drayage" && form.weightLb.trim() && !isPositiveDecimal(form.weightLb)) {
    return "Enter the total weight in pounds.";
  }
  if (!areDimensionsReady(form)) return "Enter length, width, and height together.";
  if (!/^\d+$/.test(form.packagingQuantity) || Number(form.packagingQuantity) < 1) {
    return "Enter the packaging quantity.";
  }
  if (form.serviceType === "Local" && !form.rateType) return "Select the rate type.";
  if (clientForm) {
    if (!isGeneralComplete(form, true, preparerEmails)) return "Enter the company name, the company email, and your email.";
    return null;
  }
  if (form.serviceType === "Drayage" && form.priceAvailable === null) {
    return "Confirm whether the price is already available.";
  }
  if (form.serviceType !== "Local" && !priceIsPending(form) && !isPositiveDecimal(form.costAmount)) return "Enter the cost.";
  if ((form.serviceType === "Local" || priceIsPending(form)) && form.costAmount.trim() && !isPositiveDecimal(form.costAmount)) {
    return "Enter a valid cost.";
  }
  if (!priceIsPending(form) && !isPositiveDecimal(form.saleAmount)) return "Enter the sale value.";
  if (priceIsPending(form) && form.quoteStatus !== PRICE_PENDING_STATUS) {
    return "Quote status stays Working On The Price until a sale value is assigned.";
  }
  if (
    !priceIsPending(form) &&
    !QUOTE_STATUSES.includes(form.quoteStatus as (typeof QUOTE_STATUSES)[number])
  ) {
    return "Select the quote status.";
  }
  if (form.quoteStatus === "Won" && !form.serviceNumber.trim()) {
    return "Enter the Primus BOL or QuickApp service number for a Won quote.";
  }
  if (!isGeneralComplete(form, false, preparerEmails)) {
    return "Select the customer, add the company email, and add your email.";
  }
  return null;
}

function StepNav({
  current,
  contactComplete,
  routeComplete,
  cargoComplete,
  stacked = false,
}: {
  current: QuoteStep;
  contactComplete: boolean;
  routeComplete: boolean;
  cargoComplete: boolean;
  stacked?: boolean;
}) {
  const done: Record<QuoteStep, boolean> = {
    contact: contactComplete,
    route: routeComplete,
    cargo: cargoComplete,
  };
  return (
    <ol className={stacked ? "mt-6 flex flex-col gap-1.5" : "flex flex-wrap items-center gap-4"}>
      {STEPS.map((step, index) => {
        const active = step.id === current;
        const complete = done[step.id];
        return (
          <li key={step.id} className="flex items-center gap-2">
            <span
              className={`flex h-7 w-7 items-center justify-center rounded-full text-xs font-bold ${
                active
                  ? "bg-quick-yellow text-scrim"
                  : complete
                    ? "bg-quote-ink text-on-ink"
                    : "border border-quote-rule bg-quote-surface text-quote-ink-3"
              }`}
            >
              {complete && !active ? <Check className="h-3.5 w-3.5" aria-hidden="true" /> : index + 1}
            </span>
            <span className={`text-sm font-semibold ${active || complete ? "text-quote-ink" : "text-quote-ink-3"}`}>
              {step.label}
            </span>
          </li>
        );
      })}
    </ol>
  );
}

function RequestPanel({
  form,
  currentStep,
  quoteReady,
  submitting,
  canSubmit,
  submitLabel,
}: {
  form: QuoteFormState;
  currentStep: QuoteStep;
  quoteReady: boolean;
  submitting: boolean;
  canSubmit: boolean;
  submitLabel: string;
}) {
  const origin = shortPlace(form.origin) ?? "Pickup";
  const destination = shortPlace(form.destination) ?? "Delivery";
  const nextHint =
    currentStep === "contact"
      ? "Route and service next"
      : currentStep === "route"
        ? "Cargo specifications next"
        : "Ready to send";
  const details = [
    form.equipmentType && form.serviceType ? `${equipmentLabel(form.equipmentType)} · ${form.serviceType}` : null,
    form.rateType || null,
    form.serviceType === "Drayage"
      ? form.commodityFlags.join(", ") || null
      : form.commodity || null,
    form.weightLb.trim() ? `${form.weightLb.trim()} lb` : null,
    form.packagingType ? `${form.packagingType}${form.packagingQuantity ? ` · ${form.packagingQuantity}` : ""}` : null,
    form.clientCompanyName.trim() || null,
    form.costAmount.trim() ? `Cost $${form.costAmount.trim()}` : null,
    form.saleAmount.trim() ? `Sale $${form.saleAmount.trim()}` : null,
  ].filter((item): item is string => Boolean(item));

  return (
    <aside className="h-fit rounded-xl bg-quick-yellow p-5 text-scrim shadow-[0_18px_44px_rgba(28,27,25,0.14)] lg:sticky lg:top-24">
      <p className="text-xs font-bold uppercase tracking-[0.18em]">Your request</p>
      <p className="mt-5 font-display text-3xl font-bold leading-none">{origin}</p>
      <ArrowDown className="my-3 h-4 w-4" aria-hidden="true" />
      <p className="font-display text-3xl font-bold leading-none">{destination}</p>
      <div className="my-5 border-t border-dashed border-[#141414]/25" />
      {details.length > 0 ? (
        <ul className="space-y-1 text-sm font-semibold">
          {details.map((item) => (
            <li key={item}>{item}</li>
          ))}
        </ul>
      ) : (
        <p className="text-sm font-semibold">{nextHint}</p>
      )}
      {details.length > 0 && !quoteReady ? <p className="mt-3 text-sm font-medium">{nextHint}</p> : null}
      {quoteReady ? (
        <button type="submit" className={`${PRIMARY_BUTTON_CLASS} mt-6 flex w-full`} disabled={submitting || !canSubmit}>
          {submitting ? "Saving quote…" : submitLabel}
          <ArrowRight className="h-4 w-4" aria-hidden="true" />
        </button>
      ) : null}
    </aside>
  );
}

function SuccessCard({
  created,
  summary,
  copied,
  updated,
  platform,
  onCopy,
  onReset,
}: {
  created: { quote_number: string; valid_until?: string };
  summary: QuoteSummary;
  copied: boolean;
  updated: boolean;
  platform: boolean;
  onCopy: () => void;
  onReset: () => void;
}) {
  const rows = [
    ["Company name", summary.companyName],
    ["Company email", summary.companyEmail],
    ["Origin", summary.origin],
    ["Destination", summary.destination],
    ["Service type", summary.serviceType],
    ["Equipment type", summary.equipmentType],
    ["Commodity", summary.commodity],
    ["Weight", summary.weight],
    ["Packaging", summary.packaging],
    ["Quantity", summary.quantity],
    ["Rate type", summary.rateType],
    ["Cost", platform ? summary.cost : ""],
    ["Sale value", platform ? summary.saleValue : ""],
    ["Your email", summary.preparerEmail],
    ["Quote status", platform ? summary.quoteStatus : ""],
  ].filter(([, value]) => Boolean(value));

  return (
    <section className="mt-10 animate-slide-up rounded-xl border border-t-[3px] border-quote-rule border-t-quick-yellow bg-quote-surface p-6 shadow-[0_12px_40px_rgba(28,27,25,0.08)] sm:p-8" aria-live="polite">
      <div className="flex h-12 w-12 items-center justify-center rounded-full bg-quick-yellow text-scrim">
        <Check className="h-6 w-6" aria-hidden="true" />
      </div>
      <h2 className="mt-4 font-serif text-3xl font-normal text-quote-ink">
        {updated ? "Quote updated" : platform ? "Your quote is in" : "We received your request"}
      </h2>
      {platform && created.valid_until ? (
        <p className="mt-2 text-sm text-quote-ink-2">
          Valid for 72 hours, until {formatDateTime(new Date(created.valid_until))}.
        </p>
      ) : platform ? null : (
        <p className="mt-2 text-sm text-quote-ink-2">Our team will contact you about your quote.</p>
      )}
      <div className="mt-6 flex flex-wrap items-center gap-3">
        <p className="text-3xl font-semibold tabular-nums tracking-tight text-quote-ink">{created.quote_number}</p>
        <button type="button" onClick={onCopy} className="inline-flex items-center gap-2 rounded-md border border-quote-rule bg-quote-surface px-3 py-2 text-xs font-semibold text-quote-ink transition hover:border-quote-ink">
          <Copy className="h-3.5 w-3.5" aria-hidden="true" />
          {copied ? "Copied" : "Copy number"}
        </button>
      </div>
      <dl className="mt-8 grid gap-4 sm:grid-cols-2">
        {rows.map(([label, value]) => (
          <div key={label}>
            <dt className="text-[11px] font-semibold uppercase tracking-[0.16em] text-quote-ink-3">{label}</dt>
            <dd className="mt-1 text-sm text-quote-ink">{value}</dd>
          </div>
        ))}
      </dl>
      <div className="mt-8 flex flex-col-reverse gap-3 sm:flex-row">
        {platform ? null : (
          <Link href="/" className={SECONDARY_BUTTON_CLASS}>
            Back to home
          </Link>
        )}
        <button type="button" onClick={onReset} className={PRIMARY_BUTTON_CLASS}>
          {platform ? "New quote" : "Start another quote"}
        </button>
      </div>
    </section>
  );
}

function Reveal({ children }: { children: ReactNode }) {
  const ref = useRef<HTMLDivElement>(null);

  useEffect(() => {
    ref.current?.scrollIntoView({ behavior: "smooth", block: "nearest" });
  }, []);

  return (
    <div ref={ref} className="scroll-mt-24 animate-slide-up">
      {children}
    </div>
  );
}

const INLAND_COUNTRIES = ["UNITED STATES", "CANADA"] as const;
const CA_PROVINCES = new Set(["AB", "BC", "MB", "NB", "NL", "NS", "NT", "NU", "ON", "PE", "QC", "SK", "YT"]);

function countryForState(code: string): string {
  return CA_PROVINCES.has(code.toUpperCase()) ? "CANADA" : "UNITED STATES";
}

function countryMatchesQuery(country: (typeof INLAND_COUNTRIES)[number], query: string): boolean {
  if (!query) return true;
  const aliases = country === "CANADA" ? ["CANADA", "CA"] : ["UNITED STATES", "USA", "US"];
  return aliases.some((alias) => alias.startsWith(query) || (query.length >= 3 && alias.includes(query)));
}

function selectedInlandCountry(typed: string): string | null {
  const query = typed.trim().toUpperCase();
  if (query.length < 2) return null;
  const matches = INLAND_COUNTRIES.filter((country) => countryMatchesQuery(country, query));
  return matches.length === 1 ? matches[0] : null;
}

function InlandLocationField({
  title,
  idPrefix,
  value,
  onChange,
}: {
  title: string;
  idPrefix: string;
  value: LocationValue;
  onChange: (value: LocationValue) => void;
}) {
  const [text, setText] = useState({
    zip: value.zip,
    country: value.country,
    city: value.city,
    state: value.state,
    address: value.address,
  });
  const [states, setStates] = useState<PublicQuoteStateOption[]>([]);
  const [cities, setCities] = useState<PublicQuoteCityMatch[]>([]);
  const [cityZips, setCityZips] = useState<string[]>([]);
  const [zipMatches, setZipMatches] = useState<PublicQuoteLocationMatch[]>([]);
  const [openField, setOpenField] = useState<"zip" | "country" | "city" | "state" | null>(null);
  const [loadError, setLoadError] = useState("");
  const rootRef = useRef<HTMLDivElement>(null);
  const sentKey = useRef("");
  const addressRef = useRef(value.address);
  addressRef.current = text.address;
  const countryFilter = selectedInlandCountry(text.country);
  const selectedState = states.find(
    (item) =>
      item.code.toLowerCase() === text.state.trim().toLowerCase() ||
      item.name.toLowerCase() === text.state.trim().toLowerCase(),
  );

  useEffect(() => {
    let cancelled = false;
    apiListPublicQuoteStates()
      .then((rows) => {
        if (!cancelled) setStates(rows);
      })
      .catch(() => {
        if (!cancelled) setLoadError("Locations are unavailable right now.");
      });
    return () => {
      cancelled = true;
    };
  }, []);

  useEffect(() => {
    const key = `${value.zip}|${value.country}|${value.city}|${value.state}|${value.address}`;
    if (key === sentKey.current) return;
    sentKey.current = key;
    if (!value.zip && !value.city && !value.state && !value.address) {
      setText({ zip: "", country: "", city: "", state: "", address: "" });
      return;
    }
    setText({
      zip: value.zip,
      country: value.country,
      city: value.city,
      state: value.state,
      address: value.address,
    });
  }, [value.address, value.city, value.country, value.state, value.zip]);

  useEffect(() => {
    if (!openField) return;
    function closeOnOutsideClick(event: MouseEvent) {
      if (!rootRef.current?.contains(event.target as Node)) setOpenField(null);
    }
    document.addEventListener("mousedown", closeOnOutsideClick);
    return () => document.removeEventListener("mousedown", closeOnOutsideClick);
  }, [openField]);

  useEffect(() => {
    const term = text.city.trim();
    if (term.length < 2 || (value.city === term && value.state && value.zip)) {
      setCities([]);
      return;
    }
    let cancelled = false;
    const timer = window.setTimeout(() => {
      apiSearchPublicQuoteCities(term, selectedState?.code)
        .then((rows) => {
          if (cancelled) return;
          const narrowed = countryFilter ? rows.filter((row) => countryForState(row.state_code) === countryFilter) : rows;
          setCities(narrowed);
        })
        .catch(() => {
          if (!cancelled) setCities([]);
        });
    }, 250);
    return () => {
      cancelled = true;
      window.clearTimeout(timer);
    };
  }, [countryFilter, selectedState?.code, text.city, value.city, value.state, value.zip]);

  useEffect(() => {
    const term = text.zip.trim();
    if (cityZips.length > 0 || term.length < 2 || (value.zip === term && value.state && value.city)) {
      setZipMatches([]);
      return;
    }
    let cancelled = false;
    const timer = window.setTimeout(() => {
      apiLookupPublicQuoteZip(term, selectedState?.code)
        .then((rows) => {
          if (cancelled) return;
          const narrowed = rows.filter((row) => {
            if (countryFilter && countryForState(row.state_code) !== countryFilter) return false;
            return true;
          });
          if (narrowed.length === 1 && narrowed[0].zip_code.toUpperCase() === term.toUpperCase()) {
            commitPlace(narrowed[0].state_code, narrowed[0].city, narrowed[0].zip_code);
            return;
          }
          setZipMatches(narrowed);
        })
        .catch(() => {
          if (!cancelled) setZipMatches([]);
        });
    }, 250);
    return () => {
      cancelled = true;
      window.clearTimeout(timer);
    };
  }, [cityZips.length, countryFilter, selectedState?.code, text.zip, value.city, value.state, value.zip]);

  useEffect(() => {
    if (cityZips.length < 2) return;
    const term = text.zip.trim().toUpperCase();
    if (term.length < 3 || !selectedState) return;
    const matches = cityZips.filter((zip) => zip.toUpperCase().startsWith(term));
    if (matches.length !== 1) return;
    commitPlace(selectedState.code, text.city, matches[0]);
  }, [cityZips, selectedState, text.city, text.zip]);

  function commitPlace(state: string, city: string, zip: string, address = addressRef.current) {
    const next = {
      ...EMPTY_LOCATION,
      state,
      city,
      zip,
      country: countryForState(state),
      address,
    };
    sentKey.current = `${next.zip}|${next.country}|${next.city}|${next.state}|${next.address}`;
    setText({ zip: next.zip, country: next.country, city: next.city, state: next.state, address });
    setOpenField(null);
    setCities([]);
    setZipMatches([]);
    setCityZips([]);
    onChange(next);
  }

  function clearCommitted() {
    if (!value.state && !value.city && !value.zip) return;
    sentKey.current = "||||";
    onChange(EMPTY_LOCATION);
  }

  function chooseCountry(country: string) {
    setText((current) => ({
      ...current,
      country,
      state: current.state && countryForState(current.state) === country ? current.state : "",
      city: current.state && countryForState(current.state) === country ? current.city : "",
      zip: current.state && countryForState(current.state) === country ? current.zip : "",
    }));
    setOpenField(null);
    if (value.state && countryForState(value.state) !== country) {
      setCityZips([]);
      clearCommitted();
    }
  }

  function chooseState(option: PublicQuoteStateOption) {
    setText((current) => ({
      ...current,
      state: option.code,
      country: countryForState(option.code),
      city: "",
      zip: "",
    }));
    setCityZips([]);
    setOpenField(null);
    clearCommitted();
  }

  function chooseCity(match: PublicQuoteCityMatch) {
    setText((current) => ({
      ...current,
      city: match.city,
      state: match.state_code,
      country: countryForState(match.state_code),
      zip: "",
    }));
    setCities([]);
    setOpenField(null);
    if (match.zip_count === 1) {
      commitPlace(match.state_code, match.city, match.zip_code);
      return;
    }
    clearCommitted();
    apiListPublicQuoteZips(match.state_code, match.city)
      .then((zips) => {
        if (zips.length === 1) {
          commitPlace(match.state_code, match.city, zips[0]);
          return;
        }
        setCityZips(zips);
        setOpenField("zip");
      })
      .catch(() => setLoadError("Locations are unavailable right now."));
  }

  const stateOptions = states.filter((item) => {
    if (countryFilter && countryForState(item.code) !== countryFilter) return false;
    const query = text.state.trim().toLowerCase();
    if (!query) return true;
    return item.code.toLowerCase().includes(query) || item.name.toLowerCase().includes(query);
  });
  const countryOptions = INLAND_COUNTRIES.filter((country) => countryMatchesQuery(country, text.country.trim().toUpperCase()));
  const zipOptions = cityZips.length
    ? cityZips
        .filter((zip) => zip.toUpperCase().startsWith(text.zip.trim().toUpperCase()))
        .map((zip) => ({ zip, city: text.city, state: selectedState?.code || text.state }))
    : zipMatches.map((match) => ({ zip: match.zip_code, city: match.city, state: match.state_code }));

  return (
    <div ref={rootRef}>
      <p className={LABEL_CLASS}>{title}</p>
      <div className="grid gap-2">
        <div className={`relative ${openField === "zip" ? "z-20" : ""}`}>
          <label className={LABEL_CLASS} htmlFor={`${idPrefix}-zip`}>
            ZIP code
            <span className="text-quote-neg"> *</span>
          </label>
          <input
            id={`${idPrefix}-zip`}
            value={text.zip}
            placeholder="Search ZIP code"
            autoComplete="off"
            className={FIELD_CLASS}
            onFocus={() => setOpenField("zip")}
            onChange={(event) => {
              setText((current) => ({ ...current, zip: event.target.value.toUpperCase() }));
              setOpenField("zip");
              clearCommitted();
            }}
          />
          {openField === "zip" && zipOptions.length > 0 ? (
            <ul className="absolute z-20 mt-1 max-h-56 w-full overflow-auto rounded-lg border border-quote-rule bg-quote-surface shadow-lg">
              {zipOptions.map((option) => (
                <li key={`${option.state}-${option.city}-${option.zip}`}>
                  <button
                    type="button"
                    className="block w-full px-3 py-2 text-left text-sm text-quote-ink hover:bg-quick-yellow/40"
                    onClick={() => commitPlace(option.state, option.city, option.zip)}
                  >
                    {option.zip} — {option.city}, {option.state}
                  </button>
                </li>
              ))}
            </ul>
          ) : null}
        </div>
        <div className={`relative ${openField === "country" ? "z-20" : ""}`}>
          <label className={LABEL_CLASS} htmlFor={`${idPrefix}-country`}>
            Country
            <span className="text-quote-neg"> *</span>
          </label>
          <input
            id={`${idPrefix}-country`}
            value={text.country}
            placeholder="Country"
            autoComplete="off"
            className={FIELD_CLASS}
            onFocus={() => setOpenField("country")}
            onChange={(event) => {
              setText((current) => ({ ...current, country: event.target.value.toUpperCase() }));
              setOpenField("country");
            }}
          />
          {openField === "country" && countryOptions.length > 0 ? (
            <ul className="absolute z-20 mt-1 max-h-56 w-full overflow-auto rounded-lg border border-quote-rule bg-quote-surface shadow-lg">
              {countryOptions.map((country) => (
                <li key={country}>
                  <button
                    type="button"
                    className="block w-full px-3 py-2 text-left text-sm text-quote-ink hover:bg-quick-yellow/40"
                    onClick={() => chooseCountry(country)}
                  >
                    {country}
                  </button>
                </li>
              ))}
            </ul>
          ) : null}
        </div>
        <div className={`relative ${openField === "city" ? "z-20" : ""}`}>
          <label className={LABEL_CLASS} htmlFor={`${idPrefix}-city`}>
            City
            <span className="text-quote-neg"> *</span>
          </label>
          <input
            id={`${idPrefix}-city`}
            value={text.city}
            placeholder="Search city"
            autoComplete="off"
            className={FIELD_CLASS}
            onFocus={() => setOpenField("city")}
            onChange={(event) => {
              setText((current) => ({ ...current, city: event.target.value }));
              setOpenField("city");
              setCityZips([]);
              clearCommitted();
            }}
          />
          {openField === "city" && cities.length > 0 ? (
            <ul className="absolute z-20 mt-1 max-h-56 w-full overflow-auto rounded-lg border border-quote-rule bg-quote-surface shadow-lg">
              {cities.map((match) => (
                <li key={`${match.state_code}-${match.city}`}>
                  <button
                    type="button"
                    className="block w-full px-3 py-2 text-left text-sm text-quote-ink hover:bg-quick-yellow/40"
                    onClick={() => chooseCity(match)}
                  >
                    {match.city}, {match.state_code}
                  </button>
                </li>
              ))}
            </ul>
          ) : null}
        </div>
        <div className={`relative ${openField === "state" ? "z-20" : ""}`}>
          <label className={LABEL_CLASS} htmlFor={`${idPrefix}-state`}>
            State
            <span className="text-quote-neg"> *</span>
          </label>
          <input
            id={`${idPrefix}-state`}
            value={text.state}
            placeholder="Search state"
            autoComplete="off"
            className={FIELD_CLASS}
            onFocus={() => setOpenField("state")}
            onChange={(event) => {
              setText((current) => ({ ...current, state: event.target.value.toUpperCase() }));
              setOpenField("state");
              setCityZips([]);
              clearCommitted();
            }}
          />
          {openField === "state" && stateOptions.length > 0 ? (
            <ul className="absolute z-20 mt-1 max-h-56 w-full overflow-auto rounded-lg border border-quote-rule bg-quote-surface shadow-lg">
              {stateOptions.map((option) => (
                <li key={option.code}>
                  <button
                    type="button"
                    className="block w-full px-3 py-2 text-left text-sm text-quote-ink hover:bg-quick-yellow/40"
                    onClick={() => chooseState(option)}
                  >
                    {option.code} — {option.name}
                  </button>
                </li>
              ))}
            </ul>
          ) : null}
        </div>
        <div>
          <label className={LABEL_CLASS} htmlFor={`${idPrefix}-address`}>
            Address
            <span className="text-quote-neg"> *</span>
          </label>
          <input
            id={`${idPrefix}-address`}
            value={text.address}
            placeholder="Type the street address"
            autoComplete="off"
            className={FIELD_CLASS}
            onChange={(event) => {
              const address = event.target.value;
              addressRef.current = address;
              setText((current) => ({ ...current, address }));
              if (value.state && value.city && value.zip && value.country) {
                const next = { ...value, name: "", address };
                sentKey.current = `${next.zip}|${next.country}|${next.city}|${next.state}|${next.address}`;
                onChange(next);
              }
            }}
          />
        </div>
        {loadError ? <p className="text-sm text-quote-neg">{loadError}</p> : null}
      </div>
    </div>
  );
}

const PORT_FIELDS = [
  { key: "name", label: "Name", placeholder: "Search port name" },
  { key: "city", label: "City", placeholder: "Search city" },
  { key: "zip", label: "ZIP code", placeholder: "Search ZIP code" },
  { key: "country", label: "Country", placeholder: "Country" },
  { key: "state", label: "State", placeholder: "State" },
  { key: "address", label: "Address", placeholder: "Address" },
] as const;

type PortFieldKey = (typeof PORT_FIELDS)[number]["key"];

const EMPTY_PORT_TEXT: Record<PortFieldKey, string> = {
  name: "",
  city: "",
  zip: "",
  country: "",
  state: "",
  address: "",
};

function portText(port: PublicQuotePort): Record<PortFieldKey, string> {
  return {
    name: port.port_name,
    city: port.city,
    zip: port.zip_code,
    country: port.country,
    state: port.state_code,
    address: port.address,
  };
}

function locationFromPort(port: PublicQuotePort): LocationValue {
  return {
    country: port.country,
    state: port.state_code,
    city: port.city,
    name: port.port_name,
    address: port.address,
    zip: port.zip_code,
  };
}

function portFieldValue(port: PublicQuotePort, field: PortFieldKey): string {
  return portText(port)[field];
}

function zipMatches(portZip: string, query: string): boolean {
  const typed = query.trim().toUpperCase();
  if (!typed) return true;
  const stored = portZip.toUpperCase();
  const compactTyped = typed.replace(/\s/g, "");
  const compactStored = stored.replace(/\s/g, "");
  if (stored.startsWith(typed) || compactStored.startsWith(compactTyped)) return true;
  if (/^\d+$/.test(compactTyped) && /^\d+$/.test(compactStored)) {
    return compactStored.replace(/^0+/, "").startsWith(compactTyped.replace(/^0+/, ""));
  }
  return false;
}

function portMatches(port: PublicQuotePort, text: Record<PortFieldKey, string>, ignore?: PortFieldKey): boolean {
  return PORT_FIELDS.every((field) => {
    if (field.key === ignore) return true;
    const query = text[field.key].trim();
    if (!query) return true;
    if (field.key === "zip") return zipMatches(port.zip_code, query);
    return portFieldValue(port, field.key).toLowerCase().includes(query.toLowerCase());
  });
}

function PortLocationField({
  title,
  idPrefix,
  value,
  onChange,
}: {
  title: string;
  idPrefix: string;
  value: LocationValue;
  onChange: (value: LocationValue) => void;
}) {
  const [ports, setPorts] = useState<PublicQuotePort[]>([]);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [text, setText] = useState<Record<PortFieldKey, string>>(EMPTY_PORT_TEXT);
  const [openField, setOpenField] = useState<PortFieldKey | null>(null);
  const rootRef = useRef<HTMLDivElement>(null);
  const sentKey = useRef("");

  useEffect(() => {
    let cancelled = false;
    apiListPublicQuotePorts()
      .then((rows) => {
        if (!cancelled) setPorts(rows);
      })
      .catch(() => {
        if (!cancelled) setLoadError("Could not load ports.");
      });
    return () => {
      cancelled = true;
    };
  }, []);

  useEffect(() => {
    const key = `${value.zip}|${value.name}|${value.address}`;
    if (key === sentKey.current) return;
    sentKey.current = key;
    if (!value.zip && !value.name && !value.city) {
      setText(EMPTY_PORT_TEXT);
      return;
    }
    setText({
      name: value.name,
      city: value.city,
      zip: value.zip,
      country: value.country,
      state: value.state,
      address: value.address,
    });
  }, [value.address, value.city, value.country, value.name, value.state, value.zip]);

  useEffect(() => {
    if (!openField) return;
    function closeOnOutsideClick(event: MouseEvent) {
      if (!rootRef.current?.contains(event.target as Node)) setOpenField(null);
    }
    document.addEventListener("mousedown", closeOnOutsideClick);
    return () => document.removeEventListener("mousedown", closeOnOutsideClick);
  }, [openField]);

  function commit(port: PublicQuotePort) {
    const next = locationFromPort(port);
    sentKey.current = `${next.zip}|${next.name}|${next.address}`;
    setText(portText(port));
    setOpenField(null);
    onChange(next);
  }

  function applyText(next: Record<PortFieldKey, string>) {
    const matched = ports.filter((port) => portMatches(port, next));
    if (matched.length === 1 && PORT_FIELDS.every((field) => portFieldValue(matched[0], field.key) === next[field.key])) {
      commit(matched[0]);
      return;
    }
    setText(next);
    if (value.name || value.zip) {
      sentKey.current = "||";
      onChange(EMPTY_LOCATION);
    }
  }

  function chooseValue(field: PortFieldKey, exact: string) {
    const next = { ...text, [field]: exact };
    const matched = ports.filter((port) => portMatches(port, next));
    if (matched.length === 1) {
      commit(matched[0]);
      return;
    }
    const cleaned = { ...next };
    for (const item of PORT_FIELDS) {
      if (item.key === field) continue;
      const values = [...new Set(matched.map((port) => portFieldValue(port, item.key)))];
      if (values.length === 1) cleaned[item.key] = values[0];
      else if (cleaned[item.key] && !values.includes(cleaned[item.key])) cleaned[item.key] = "";
    }
    applyText(cleaned);
    setOpenField(null);
  }

  function choosePort(port: PublicQuotePort) {
    commit(port);
  }

  return (
    <div ref={rootRef}>
      <p className={LABEL_CLASS}>{title}</p>
      <div className="grid gap-2">
        {PORT_FIELDS.map((field) => {
          const pool = ports.filter((port) => portMatches(port, text, field.key));
          const query = text[field.key].trim().toLowerCase();
          const narrowed = pool.filter((port) => {
            if (!query) return true;
            if (field.key === "zip") return zipMatches(port.zip_code, text[field.key]);
            return portFieldValue(port, field.key).toLowerCase().includes(query);
          });
          const portOptions = field.key === "name" || field.key === "address" ? narrowed : [];
          const valueOptions =
            field.key === "name" || field.key === "address"
              ? []
              : [...new Set(narrowed.map((port) => portFieldValue(port, field.key)))].sort();
          const constrained = PORT_FIELDS.some((item) => item.key !== field.key && text[item.key].trim().length > 0);
          const showList = openField === field.key && (query.length >= 1 || constrained);
          return (
            <div key={field.key} className={`relative ${openField === field.key ? "z-20" : ""}`}>
              <label className={LABEL_CLASS} htmlFor={`${idPrefix}-${field.key}`}>
                {field.label}
              </label>
              <input
                id={`${idPrefix}-${field.key}`}
                value={text[field.key]}
                placeholder={field.placeholder}
                autoComplete="off"
                className={FIELD_CLASS}
                onFocus={() => setOpenField(field.key)}
                onChange={(event) => {
                  const nextValue = field.key === "zip" || field.key === "state" || field.key === "country"
                    ? event.target.value.toUpperCase()
                    : event.target.value;
                  setOpenField(field.key);
                  applyText({ ...text, [field.key]: nextValue });
                }}
              />
              {showList ? (
                <ul className="absolute z-30 mt-2 max-h-64 w-full overflow-y-auto rounded-lg border border-quote-rule bg-quote-surface py-1 shadow-[0_16px_40px_rgba(28,27,25,0.16)]">
                  {portOptions.map((port) => (
                    <li key={`${port.zip_code}-${port.port_name}-${port.address}`}>
                      <button
                        type="button"
                        className="block w-full px-3 py-2 text-left text-sm text-quote-ink hover:bg-quick-yellow/40"
                        onClick={() => choosePort(port)}
                      >
                        <span className="font-semibold">{portFieldValue(port, field.key)}</span>
                        <span className="mt-0.5 block truncate text-quote-ink-2">
                          {field.key === "name"
                            ? `${port.city}, ${port.state_code} ${port.zip_code}`
                            : `${port.port_name} · ${port.city}`}
                        </span>
                      </button>
                    </li>
                  ))}
                  {valueOptions.map((option) => (
                    <li key={option}>
                      <button
                        type="button"
                        className="block w-full px-3 py-2 text-left text-sm text-quote-ink hover:bg-quick-yellow/40"
                        onClick={() => chooseValue(field.key, option)}
                      >
                        {option}
                      </button>
                    </li>
                  ))}
                  {portOptions.length === 0 && valueOptions.length === 0 ? (
                    <li className="px-3 py-2 text-sm text-quote-ink-3">No matches.</li>
                  ) : null}
                </ul>
              ) : null}
            </div>
          );
        })}
      </div>
      {loadError ? (
        <p className="mt-2 text-sm text-quote-neg" role="alert">
          {loadError}
        </p>
      ) : null}
    </div>
  );
}

function FtlLocationField({
  title,
  idPrefix,
  value,
  onChange,
}: {
  title: string;
  idPrefix: string;
  value: LocationValue;
  onChange: (value: LocationValue) => void;
}) {
  const [states, setStates] = useState<PublicQuoteStateOption[]>([]);
  const [stateText, setStateText] = useState(value.state);
  const [cityText, setCityText] = useState(value.city);
  const [zipText, setZipText] = useState(value.zip);
  const [cities, setCities] = useState<PublicQuoteCityMatch[]>([]);
  const [cityZips, setCityZips] = useState<string[]>([]);
  const [zipMatches, setZipMatches] = useState<PublicQuoteLocationMatch[]>([]);
  const [open, setOpen] = useState<"state" | "city" | "zip" | null>(null);
  const [loadError, setLoadError] = useState("");
  const rootRef = useRef<HTMLDivElement>(null);
  const sentKey = useRef("");
  const selectedState = states.find(
    (item) =>
      item.code.toLowerCase() === stateText.trim().toLowerCase() ||
      item.name.toLowerCase() === stateText.trim().toLowerCase(),
  );

  useEffect(() => {
    let cancelled = false;
    apiListPublicQuoteStates()
      .then((rows) => {
        if (!cancelled) setStates(rows);
      })
      .catch(() => {
        if (!cancelled) setLoadError("Locations are unavailable right now.");
      });
    return () => {
      cancelled = true;
    };
  }, []);

  useEffect(() => {
    const key = `${value.state}|${value.city}|${value.zip}`;
    if (key === sentKey.current) return;
    sentKey.current = key;
    if (!value.state && !value.city && !value.zip) {
      setStateText("");
      setCityText("");
      setZipText("");
      setCityZips([]);
      return;
    }
    setStateText(value.state);
    setCityText(value.city);
    setZipText(value.zip);
  }, [value.city, value.state, value.zip]);

  useEffect(() => {
    if (!open) return;
    function closeOnOutsideClick(event: MouseEvent) {
      if (!rootRef.current?.contains(event.target as Node)) setOpen(null);
    }
    document.addEventListener("mousedown", closeOnOutsideClick);
    return () => document.removeEventListener("mousedown", closeOnOutsideClick);
  }, [open]);

  useEffect(() => {
    const term = cityText.trim();
    if (term.length < 2 || (value.city === term && value.state && value.zip)) {
      setCities([]);
      return;
    }
    let cancelled = false;
    const timer = window.setTimeout(() => {
      apiSearchPublicQuoteCities(term, selectedState?.code)
        .then((rows) => {
          if (!cancelled) setCities(rows);
        })
        .catch(() => {
          if (!cancelled) setCities([]);
        });
    }, 250);
    return () => {
      cancelled = true;
      window.clearTimeout(timer);
    };
  }, [cityText, selectedState?.code, value.city, value.state, value.zip]);

  useEffect(() => {
    const term = zipText.trim();
    if (cityZips.length > 0 || term.length < 2 || (value.zip === term && value.state && value.city)) {
      setZipMatches([]);
      return;
    }
    let cancelled = false;
    const timer = window.setTimeout(() => {
      apiLookupPublicQuoteZip(term, selectedState?.code)
        .then((rows) => {
          if (cancelled) return;
          if (rows.length === 1 && rows[0].zip_code === term) {
            commit({ state: rows[0].state_code, city: rows[0].city, zip: rows[0].zip_code });
            return;
          }
          setZipMatches(rows);
        })
        .catch(() => {
          if (!cancelled) setZipMatches([]);
        });
    }, 250);
    return () => {
      cancelled = true;
      window.clearTimeout(timer);
    };
  }, [cityZips.length, selectedState?.code, value.city, value.state, value.zip, zipText]);

  useEffect(() => {
    if (cityZips.length < 2 || zipText.trim().length < 3) return;
    const matches = cityZips.filter((zip) => zip.startsWith(zipText.trim()));
    if (matches.length !== 1) return;
    commit({ state: selectedState?.code || stateText, city: cityText, zip: matches[0] });
  }, [cityText, cityZips, selectedState?.code, stateText, zipText]);

  function commit(next: { state: string; city: string; zip: string }) {
    sentKey.current = `${next.state}|${next.city}|${next.zip}`;
    setStateText(next.state);
    setCityText(next.city);
    setZipText(next.zip);
    setOpen(null);
    setCities([]);
    setZipMatches([]);
    setCityZips([]);
    onChange({ ...EMPTY_LOCATION, state: next.state, city: next.city, zip: next.zip });
  }

  function clearCommitted() {
    if (!value.state && !value.city && !value.zip) return;
    sentKey.current = "||";
    onChange(EMPTY_LOCATION);
  }

  function chooseState(option: PublicQuoteStateOption) {
    setStateText(option.code);
    setOpen(null);
    if (value.state && value.state !== option.code) {
      setCityText("");
      setZipText("");
      setCityZips([]);
      clearCommitted();
    }
  }

  function chooseCity(match: PublicQuoteCityMatch) {
    setCityText(match.city);
    setStateText(match.state_code);
    setCities([]);
    setOpen(null);
    if (match.zip_count === 1) {
      commit({ state: match.state_code, city: match.city, zip: match.zip_code });
      return;
    }
    setZipText("");
    clearCommitted();
    apiListPublicQuoteZips(match.state_code, match.city)
      .then((zips) => {
        if (zips.length === 1) {
          commit({ state: match.state_code, city: match.city, zip: zips[0] });
          return;
        }
        setCityZips(zips);
        setOpen("zip");
      })
      .catch(() => setLoadError("Locations are unavailable right now."));
  }

  const stateOptions = states.filter((item) => {
    const query = stateText.trim().toLowerCase();
    if (!query) return true;
    return item.code.toLowerCase().includes(query) || item.name.toLowerCase().includes(query);
  });
  const visibleZips = cityZips.filter((zip) => zip.startsWith(zipText.trim()));

  return (
    <div ref={rootRef}>
      <p className="text-sm font-semibold text-quote-ink">{title}</p>
      <div className="mt-3 grid gap-3">
        <div className="relative">
          <label className={LABEL_CLASS} htmlFor={`${idPrefix}-state`}>
            State
            <span className="text-quote-neg"> *</span>
          </label>
          <input
            id={`${idPrefix}-state`}
            value={stateText}
            placeholder="Search state"
            autoComplete="off"
            className={FIELD_CLASS}
            onFocus={() => setOpen("state")}
            onChange={(event) => {
              const next = event.target.value;
              setStateText(next);
              setOpen("state");
              setCityZips([]);
              if (value.zip) {
                setCityText("");
                setZipText("");
                clearCommitted();
              }
            }}
          />
          {open === "state" && stateOptions.length > 0 ? (
            <ul className="absolute z-20 mt-1 max-h-56 w-full overflow-auto rounded-lg border border-quote-rule bg-quote-surface shadow-lg">
              {stateOptions.map((option) => (
                <li key={option.code}>
                  <button
                    type="button"
                    className="block w-full px-3 py-2 text-left text-sm text-quote-ink hover:bg-quick-yellow/40"
                    onClick={() => chooseState(option)}
                  >
                    {option.code} — {option.name}
                  </button>
                </li>
              ))}
            </ul>
          ) : null}
        </div>
        <div className="relative">
          <label className={LABEL_CLASS} htmlFor={`${idPrefix}-city`}>
            City
            <span className="text-quote-neg"> *</span>
          </label>
          <input
            id={`${idPrefix}-city`}
            value={cityText}
            placeholder="Search city"
            autoComplete="off"
            className={FIELD_CLASS}
            onFocus={() => setOpen("city")}
            onChange={(event) => {
              setCityText(event.target.value);
              setOpen("city");
              setCityZips([]);
              setZipText("");
              clearCommitted();
            }}
          />
          {open === "city" && cityText.trim().length >= 2 ? (
            <ul className="absolute z-20 mt-1 max-h-56 w-full overflow-auto rounded-lg border border-quote-rule bg-quote-surface shadow-lg">
              {cities.map((option) => (
                <li key={`${option.state_code}-${option.city}`}>
                  <button
                    type="button"
                    className="block w-full px-3 py-2 text-left text-sm text-quote-ink hover:bg-quick-yellow/40"
                    onClick={() => chooseCity(option)}
                  >
                    {option.city}, {option.state_code}
                  </button>
                </li>
              ))}
              {cities.length === 0 ? <li className="px-3 py-2 text-sm text-quote-ink-3">No matches.</li> : null}
            </ul>
          ) : null}
        </div>
        <div className="relative">
          <label className={LABEL_CLASS} htmlFor={`${idPrefix}-zip`}>
            ZIP code
            <span className="text-quote-neg"> *</span>
          </label>
          <input
            id={`${idPrefix}-zip`}
            value={zipText}
            placeholder="Search ZIP code"
            inputMode="numeric"
            autoComplete="off"
            className={FIELD_CLASS}
            onFocus={() => setOpen("zip")}
            onChange={(event) => {
              setZipText(event.target.value.replace(/\D/g, "").slice(0, 10));
              setOpen("zip");
              clearCommitted();
            }}
          />
          {open === "zip" && (visibleZips.length > 0 || zipMatches.length > 0) ? (
            <ul className="absolute z-20 mt-1 max-h-56 w-full overflow-auto rounded-lg border border-quote-rule bg-quote-surface shadow-lg">
              {cityZips.length > 0
                ? visibleZips.map((zip) => (
                    <li key={zip}>
                      <button
                        type="button"
                        className="block w-full px-3 py-2 text-left text-sm text-quote-ink hover:bg-quick-yellow/40"
                        onClick={() => commit({ state: selectedState?.code || stateText, city: cityText, zip })}
                      >
                        {zip}
                      </button>
                    </li>
                  ))
                : zipMatches.map((match) => (
                    <li key={`${match.state_code}-${match.city}-${match.zip_code}`}>
                      <button
                        type="button"
                        className="block w-full px-3 py-2 text-left text-sm text-quote-ink hover:bg-quick-yellow/40"
                        onClick={() => commit({ state: match.state_code, city: match.city, zip: match.zip_code })}
                      >
                        {match.zip_code} — {match.city}, {match.state_code}
                      </button>
                    </li>
                  ))}
            </ul>
          ) : null}
        </div>
      </div>
      {loadError ? (
        <p className="mt-2 text-sm text-quote-neg" role="alert">
          {loadError}
        </p>
      ) : null}
    </div>
  );
}

function ZipLocationField({
  title,
  idPrefix,
  stateCode,
  value,
  onChange,
}: {
  title: string;
  idPrefix: string;
  stateCode?: string;
  value: LocationValue;
  onChange: (value: LocationValue) => void;
}) {
  const [query, setQuery] = useState(value.zip);
  const [matches, setMatches] = useState<PublicQuoteLocationMatch[]>([]);
  const [open, setOpen] = useState(false);
  const [loading, setLoading] = useState(false);
  const rootRef = useRef<HTMLDivElement>(null);
  const summary = placeWithZip(value);

  useEffect(() => {
    const term = query.trim();
    if (term.length < 2 || (value.zip === term && value.state && value.city)) {
      setMatches([]);
      setLoading(false);
      return;
    }
    let cancelled = false;
    setLoading(true);
    const timer = window.setTimeout(() => {
      apiLookupPublicQuoteZip(term, stateCode)
        .then((rows) => {
          if (!cancelled) setMatches(rows);
        })
        .catch(() => {
          if (!cancelled) setMatches([]);
        })
        .finally(() => {
          if (!cancelled) setLoading(false);
        });
    }, 250);
    return () => {
      cancelled = true;
      window.clearTimeout(timer);
    };
  }, [query, stateCode, value.city, value.state, value.zip]);

  useEffect(() => {
    if (!open) return;
    function closeOnOutsideClick(event: MouseEvent) {
      if (!rootRef.current?.contains(event.target as Node)) setOpen(false);
    }
    document.addEventListener("mousedown", closeOnOutsideClick);
    return () => document.removeEventListener("mousedown", closeOnOutsideClick);
  }, [open]);

  return (
    <div ref={rootRef}>
      <p className={LABEL_CLASS}>{title}</p>
      <div className="flex items-center gap-2 rounded-lg border border-quote-rule bg-quote-paper px-3 py-3">
        <MapPin className="h-4 w-4 shrink-0 text-quote-mid" aria-hidden="true" />
        <span className="truncate text-sm font-medium text-quote-ink">{summary ?? "Search a ZIP code"}</span>
      </div>
      <div className="relative mt-3">
        <label className={LABEL_CLASS} htmlFor={`${idPrefix}-zip`}>
          ZIP code
          <span className="text-quote-neg"> *</span>
        </label>
        <input
          id={`${idPrefix}-zip`}
          value={query}
          autoComplete="postal-code"
          placeholder={stateCode === "FL" ? "Type a Florida ZIP code" : "Type a ZIP code"}
          className={FIELD_CLASS}
          onFocus={() => setOpen(true)}
          onChange={(event) => {
            const next = event.target.value.toUpperCase();
            setQuery(next);
            setOpen(true);
            onChange({ zip: "", state: "", city: "", country: "", name: "", address: "" });
          }}
        />
        {open && query.trim().length >= 2 ? (
          <ul className="absolute z-30 mt-2 max-h-64 w-full overflow-y-auto rounded-lg border border-quote-rule bg-quote-surface py-1 shadow-[0_16px_40px_rgba(28,27,25,0.16)]">
            {loading ? <li className="px-3 py-2 text-sm text-quote-ink-3">Searching ZIP codes…</li> : null}
            {!loading && matches.length === 0 ? (
              <li className="px-3 py-2 text-sm text-quote-ink-3">
                {stateCode === "FL" ? "No Florida ZIP codes match." : "No ZIP codes match."}
              </li>
            ) : null}
            {matches.map((item) => (
              <li key={`${item.zip_code}-${item.city}-${item.state_code}`}>
                <button
                  type="button"
                  className="flex w-full items-center justify-between gap-3 px-3 py-2 text-left text-sm text-quote-ink hover:bg-quick-yellow/40"
                  onClick={() => {
                    onChange({
                      state: item.state_code,
                      city: item.city,
                      zip: item.zip_code,
                      country: "",
                      name: "",
                      address: "",
                    });
                    setQuery(item.zip_code);
                    setOpen(false);
                  }}
                >
                  <span className="font-semibold">{item.zip_code}</span>
                  <span className="truncate text-quote-ink-2">
                    {item.city}, {item.state_code}
                  </span>
                </button>
              </li>
            ))}
          </ul>
        ) : null}
      </div>
      <div className="mt-3 grid gap-2 sm:grid-cols-2">
        <TextField id={`${idPrefix}-state`} label="State" value={value.state} required={false} readOnly onChange={() => undefined} />
        <TextField id={`${idPrefix}-city`} label="City" value={value.city} required={false} readOnly onChange={() => undefined} />
      </div>
    </div>
  );
}

function CompanyNameField({
  catalog,
  query,
  selectedName,
  notListed,
  companyName,
  assignedBdm,
  bdms,
  onQueryChange,
  onSelect,
  onNotListedChange,
  onCompanyNameChange,
  onAssignedBdmChange,
}: {
  catalog: boolean;
  query: string;
  selectedName: string;
  notListed: boolean;
  companyName: string;
  assignedBdm: string;
  bdms: string[];
  onQueryChange: (value: string) => void;
  onSelect: (customer: PublicQuoteCustomerOption) => void;
  onNotListedChange: (checked: boolean) => void;
  onCompanyNameChange: (value: string) => void;
  onAssignedBdmChange: (value: string) => void;
}) {
  const [matches, setMatches] = useState<PublicQuoteCustomerOption[]>([]);
  const [open, setOpen] = useState(false);
  const [loading, setLoading] = useState(false);
  const [searched, setSearched] = useState(false);
  const rootRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!catalog) return;
    const term = query.trim();
    if (notListed || term.length < 2) {
      setMatches([]);
      setLoading(false);
      setSearched(false);
      return;
    }
    let cancelled = false;
    setLoading(true);
    const timer = window.setTimeout(() => {
      apiSearchPublicQuoteCustomers(term)
        .then((rows) => {
          if (!cancelled) {
            setMatches(rows);
            setSearched(true);
          }
        })
        .catch(() => {
          if (!cancelled) {
            setMatches([]);
            setSearched(true);
          }
        })
        .finally(() => {
          if (!cancelled) setLoading(false);
        });
    }, 250);
    return () => {
      cancelled = true;
      window.clearTimeout(timer);
    };
  }, [catalog, notListed, query]);

  useEffect(() => {
    if (!catalog || !open) return;
    function closeOnOutsideClick(event: MouseEvent) {
      if (!rootRef.current?.contains(event.target as Node)) setOpen(false);
    }
    document.addEventListener("mousedown", closeOnOutsideClick);
    return () => document.removeEventListener("mousedown", closeOnOutsideClick);
  }, [catalog, open]);

  if (!catalog) {
    return (
      <TextField
        id="client-company"
        label="Company name"
        value={companyName}
        autoComplete="off"
        onChange={onCompanyNameChange}
      />
    );
  }

  const typed = query.trim().toLowerCase();
  const exactMatch =
    matches.some((item) => item.name_customer.trim().toLowerCase() === typed) ||
    selectedName.trim().toLowerCase() === typed;
  const missing = searched && !loading && !notListed && typed.length >= 2 && !exactMatch;

  return (
    <div ref={rootRef} className="space-y-3">
      {notListed ? (
        <TextField
          id="client-company"
          label="Company name"
          value={companyName}
          autoComplete="organization"
          onChange={onCompanyNameChange}
        />
      ) : (
        <div className="relative">
          <label className={LABEL_CLASS} htmlFor="client-company">
            Company name
            <span className="text-quote-neg"> *</span>
          </label>
          <input
            id="client-company"
            value={query}
            autoComplete="organization"
            placeholder="Type to search a customer"
            className={FIELD_CLASS}
            onFocus={() => setOpen(true)}
            onChange={(event) => {
              onQueryChange(event.target.value);
              setOpen(true);
            }}
          />
          {open && query.trim().length >= 2 ? (
            <ul className="absolute z-30 mt-2 max-h-64 w-full overflow-y-auto rounded-lg border border-quote-rule bg-quote-surface py-1 shadow-[0_16px_40px_rgba(28,27,25,0.16)]">
              {loading ? <li className="px-3 py-2 text-sm text-quote-ink-3">Searching customers…</li> : null}
              {matches.map((item) => (
                <li key={item.name_customer}>
                  <button
                    type="button"
                    className="block w-full px-3 py-2 text-left text-sm text-quote-ink hover:bg-quick-yellow/40"
                    onClick={() => {
                      onSelect(item);
                      setOpen(false);
                    }}
                  >
                    {item.name_customer}
                  </button>
                </li>
              ))}
              {!loading && matches.length === 0 ? (
                <li className="px-3 py-2 text-sm text-quote-ink-3">No customers match.</li>
              ) : null}
            </ul>
          ) : null}
        </div>
      )}
      {missing ? (
        <label className="flex items-start gap-2 rounded-lg border border-quote-rule bg-quote-paper px-3 py-3 text-sm text-quote-ink">
          <input
            type="checkbox"
            className="mt-0.5"
            checked={notListed}
            onChange={(event) => onNotListedChange(event.target.checked)}
          />
          <span>This customer is not in the list. Enter the company name and assign a BDM.</span>
        </label>
      ) : null}
      {notListed ? (
        <div className="space-y-3">
          <label className="flex items-start gap-2 text-sm text-quote-ink">
            <input
              type="checkbox"
              className="mt-0.5"
              checked={notListed}
              onChange={(event) => onNotListedChange(event.target.checked)}
            />
            <span>Customer is not listed. Company name and BDM stay open.</span>
          </label>
          <div>
            <label className={LABEL_CLASS} htmlFor="assigned-bdm">
              BDM
              <span className="text-quote-neg"> *</span>
            </label>
            <select
              id="assigned-bdm"
              value={assignedBdm}
              className={FIELD_CLASS}
              onChange={(event) => onAssignedBdmChange(event.target.value)}
            >
              <option value="">Select a BDM</option>
              {bdms.map((name) => (
                <option key={name} value={name}>
                  {name}
                </option>
              ))}
            </select>
          </div>
        </div>
      ) : null}
    </div>
  );
}

function OptionButton({
  icon: Icon,
  label,
  selected,
  onClick,
}: {
  icon: LucideIcon;
  label: string;
  selected: boolean;
  onClick: () => void;
}) {
  return (
    <button
      type="button"
      onClick={onClick}
      aria-pressed={selected}
      className={`flex min-h-[92px] flex-col items-center justify-center gap-2 rounded-xl border px-2 py-3 text-xs font-semibold transition duration-200 ${
        selected
          ? "border-scrim bg-quick-yellow text-scrim"
          : "border-quote-rule bg-quote-surface text-quote-ink hover:-translate-y-0.5 hover:border-quick-yellow hover:shadow-[0_0_0_1px_#FDD402,0_10px_22px_rgba(28,27,25,0.1)]"
      }`}
    >
      <Icon className="h-6 w-6" aria-hidden="true" />
      {label}
    </button>
  );
}

function ChipButton({
  icon: Icon,
  label,
  selected,
  onClick,
}: {
  icon: LucideIcon;
  label: string;
  selected: boolean;
  onClick: () => void;
}) {
  return (
    <button
      type="button"
      onClick={onClick}
      aria-pressed={selected}
      className={`inline-flex items-center gap-2 rounded-full border px-4 py-2 text-sm font-semibold transition ${
        selected
          ? "border-scrim bg-quick-yellow text-scrim"
          : "border-quote-rule bg-quote-surface text-quote-ink hover:border-quick-yellow hover:shadow-[0_0_0_1px_#FDD402]"
      }`}
    >
      <Icon className="h-4 w-4" aria-hidden="true" />
      {label}
    </button>
  );
}

function StepControls({
  onClear,
  showClear = true,
  showPrevious = false,
  onPrevious,
  showContinue = false,
  continueDisabled = false,
  onContinue,
  showSubmit = false,
  submitDisabled = false,
  submitting = false,
  submitLabel = "Submit quote",
}: {
  onClear: () => void;
  showClear?: boolean;
  showPrevious?: boolean;
  onPrevious?: () => void;
  showContinue?: boolean;
  continueDisabled?: boolean;
  onContinue?: () => void;
  showSubmit?: boolean;
  submitDisabled?: boolean;
  submitting?: boolean;
  submitLabel?: string;
}) {
  return (
    <div className="mt-6 flex flex-col-reverse gap-3 sm:flex-row sm:items-center sm:justify-between">
      <div className="flex flex-col-reverse gap-3 sm:flex-row">
        {showPrevious && onPrevious ? (
          <button type="button" onClick={onPrevious} className={SECONDARY_BUTTON_CLASS}>
            <ArrowLeft className="h-4 w-4" aria-hidden="true" />
            Back
          </button>
        ) : null}
        {showClear ? (
          <button type="button" onClick={onClear} className={SECONDARY_BUTTON_CLASS}>
            <Eraser className="h-4 w-4" aria-hidden="true" />
            Clear
          </button>
        ) : null}
      </div>
      {showContinue && onContinue ? (
        <button
          type="button"
          onClick={onContinue}
          disabled={continueDisabled}
          className={PRIMARY_BUTTON_CLASS}
        >
          Continue
          <ArrowRight className="h-4 w-4" aria-hidden="true" />
        </button>
      ) : null}
      {showSubmit ? (
        <button
          type="submit"
          disabled={submitDisabled}
          className={PRIMARY_BUTTON_CLASS}
        >
          {submitting ? "Saving quote…" : submitLabel}
          <ArrowRight className="h-4 w-4" aria-hidden="true" />
        </button>
      ) : null}
    </div>
  );
}

function CountryFlag({ iso }: { iso: string }) {
  const [failed, setFailed] = useState(false);
  if (failed) {
    return <span className="w-6 shrink-0 text-[10px] font-semibold uppercase">{iso}</span>;
  }
  return (
    <img
      src={`/flags/${iso.toLowerCase()}.png`}
      alt=""
      width={24}
      height={18}
      className="h-[18px] w-6 shrink-0 rounded-sm object-cover"
      onError={() => setFailed(true)}
    />
  );
}

function PhoneField({
  idPrefix,
  prefix,
  number,
  required = true,
  onPrefixChange,
  onNumberChange,
}: {
  idPrefix: string;
  prefix: string;
  number: string;
  required?: boolean;
  onPrefixChange: (value: string) => void;
  onNumberChange: (value: string) => void;
}) {
  const [open, setOpen] = useState(false);
  const [query, setQuery] = useState("");
  const rootRef = useRef<HTMLDivElement>(null);
  const selected = PHONE_COUNTRIES.find((item) => item.iso === prefix);
  const normalizedQuery = query.trim().toLowerCase().replace(/^\+/, "");
  const matches = PHONE_COUNTRIES.filter((item) => {
    if (!normalizedQuery) return true;
    return (
      item.name.toLowerCase().includes(normalizedQuery) ||
      item.iso.toLowerCase().includes(normalizedQuery) ||
      item.dial.startsWith(normalizedQuery)
    );
  });

  useEffect(() => {
    if (!open) return;
    function closeOnOutsideClick(event: MouseEvent) {
      if (!rootRef.current?.contains(event.target as Node)) setOpen(false);
    }
    document.addEventListener("mousedown", closeOnOutsideClick);
    return () => document.removeEventListener("mousedown", closeOnOutsideClick);
  }, [open]);

  return (
    <div>
      <p className={LABEL_CLASS}>
        Phone
        {required ? <span className="text-quote-neg"> *</span> : null}
      </p>
      <div className="grid gap-2 sm:grid-cols-[minmax(0,1.15fr)_minmax(0,0.85fr)]">
        <div ref={rootRef} className="relative">
          <button
            id={`${idPrefix}-prefix`}
            type="button"
            aria-expanded={open}
            aria-haspopup="listbox"
            className={`${FIELD_CLASS} flex items-center justify-between gap-2 text-left`}
            onClick={() => setOpen((current) => !current)}
          >
            <span className="flex min-w-0 items-center gap-2">
              {selected ? (
                <>
                  <CountryFlag iso={selected.iso} />
                  <span className="truncate">{selected.name} +{selected.dial}</span>
                </>
              ) : (
                "Country code"
              )}
            </span>
          </button>
          {open ? (
            <div className="absolute z-30 mt-2 w-full min-w-[16rem] overflow-hidden rounded-lg border border-quote-rule bg-quote-surface shadow-[0_18px_44px_rgba(28,27,25,0.18)]">
              <input
                type="search"
                value={query}
                placeholder="Search country or code"
                className="w-full border-b border-quote-rule bg-transparent px-3 py-2 text-sm text-quote-ink outline-none placeholder:text-quote-ink-3"
                onChange={(event) => setQuery(event.target.value)}
              />
              <ul role="listbox" aria-label="Country calling codes" className="max-h-64 overflow-y-auto py-1">
                {matches.map((item) => (
                  <li key={item.iso}>
                    <button
                      type="button"
                      role="option"
                      aria-selected={item.iso === prefix}
                      className="flex w-full items-center gap-2 px-3 py-2 text-left text-sm text-quote-ink hover:bg-quote-neutral-bg"
                      onClick={() => {
                        onPrefixChange(item.iso);
                        setOpen(false);
                        setQuery("");
                      }}
                    >
                      <CountryFlag iso={item.iso} />
                      <span className="min-w-0 flex-1 truncate">{item.name}</span>
                      <span className="tabular-nums text-quote-ink-2">+{item.dial}</span>
                    </button>
                  </li>
                ))}
                {matches.length === 0 ? (
                  <li className="px-3 py-2 text-sm text-quote-ink-3">No countries match.</li>
                ) : null}
              </ul>
            </div>
          ) : null}
        </div>
        <div>
          <label className="sr-only" htmlFor={`${idPrefix}-phone`}>
            Phone number
          </label>
          <input
            id={`${idPrefix}-phone`}
            type="tel"
            inputMode="numeric"
            autoComplete="tel"
            value={number}
            disabled={!prefix}
            placeholder={prefix ? "Number" : "Select a country first"}
            className={`${FIELD_CLASS} disabled:cursor-not-allowed disabled:opacity-50`}
            onChange={(event) => onNumberChange(event.target.value)}
          />
        </div>
      </div>
    </div>
  );
}

function TextField({
  id,
  label,
  value,
  onChange,
  type = "text",
  autoComplete,
  inputMode,
  required = true,
  readOnly = false,
  maxLength,
  placeholder,
}: {
  id: string;
  label: string;
  value: string;
  onChange: (value: string) => void;
  type?: string;
  autoComplete?: string;
  inputMode?: "text" | "decimal" | "numeric" | "tel" | "email";
  required?: boolean;
  readOnly?: boolean;
  maxLength?: number;
  placeholder?: string;
}) {
  return (
    <div>
      <label className={LABEL_CLASS} htmlFor={id}>
        {label}
        {required ? <span className="text-quote-neg"> *</span> : null}
      </label>
      <input
        id={id}
        type={type}
        value={value}
        autoComplete={autoComplete}
        inputMode={inputMode}
        readOnly={readOnly}
        maxLength={maxLength}
        placeholder={placeholder}
        className={`${FIELD_CLASS} ${readOnly ? "bg-quote-paper" : ""}`}
        onChange={(event) => onChange(event.target.value)}
      />
    </div>
  );
}

export function GrafitoQuoteRequest(props: Omit<PublicQuotePageProps, "variant" | "preparerEmails">) {
  return <PublicQuotePage {...props} variant="public" />;
}

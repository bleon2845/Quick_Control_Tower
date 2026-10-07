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
  Layers,
  MapPin,
  MoreHorizontal,
  Package,
  Ship,
  Snowflake,
  TrainFront,
  TriangleAlert,
  Truck,
  type LucideIcon,
} from "lucide-react";
import {
  apiListPublicQuoteCities,
  apiListPublicQuoteStates,
  apiListPublicQuoteZips,
  apiSubmitPublicQuote,
} from "@/lib/api";
import type { PublicQuoteCreated, PublicQuoteStateOption } from "@/types/public-quotes";
import { dialCode, PHONE_COUNTRIES } from "@/components/quotes/phoneCountries";

const SERVICE_TYPES: Array<{ value: string; label: string; icon: LucideIcon }> = [
  { value: "FTL", label: "FTL", icon: Truck },
  { value: "LTL", label: "LTL", icon: Package },
  { value: "Intermodal", label: "Intermodal", icon: TrainFront },
  { value: "Drayage", label: "Drayage", icon: Ship },
  { value: "PTL", label: "PTL", icon: Container },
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

const COMMODITIES: Array<{ value: string; label: string; icon: LucideIcon }> = [
  { value: "General Cargo", label: "General cargo", icon: Package },
  { value: "Hazmat", label: "Hazmat", icon: TriangleAlert },
  { value: "Reefer", label: "Reefer", icon: Snowflake },
  { value: "Product", label: "Product", icon: Box },
];

const PACKAGING_TYPES: Array<{ value: string; label: string; icon: LucideIcon }> = [
  { value: "Pallet", label: "Pallet", icon: Layers },
  { value: "Boxes", label: "Boxes", icon: Box },
  { value: "Skids", label: "Skids", icon: Archive },
  { value: "Drums", label: "Drums", icon: Cylinder },
  { value: "Crates", label: "Crates", icon: Package },
];

const DIMENSIONS_REQUIRED = new Set<string>(["Dry Van 53'", "Flatbed", "Step Deck"]);

const FIELD_CLASS =
  "w-full rounded-lg border border-ledger-rule bg-ledger-surface px-3 py-2.5 text-sm text-ledger-ink outline-none transition-colors placeholder:text-ledger-ink-3 focus:border-ledger-ink focus:ring-2 focus:ring-quick-yellow/40";

const PRIMARY_BUTTON_CLASS =
  "inline-flex items-center justify-center gap-2 rounded-md bg-[#141414] px-6 py-3 text-sm font-semibold text-white transition hover:bg-black active:scale-[0.98]";

const SECONDARY_BUTTON_CLASS =
  "inline-flex items-center justify-center gap-2 rounded-md border border-ledger-rule bg-ledger-surface px-5 py-3 text-sm font-semibold text-ledger-ink transition hover:border-ledger-ink active:scale-[0.98]";

const LABEL_CLASS = "mb-1.5 block text-[11px] font-semibold uppercase tracking-[0.16em] text-ledger-ink-2";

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
}

interface QuoteFormState {
  clientCompanyName: string;
  clientEmail: string;
  clientPhonePrefix: string;
  clientPhone: string;
  executiveName: string;
  executiveEmail: string;
  executivePhonePrefix: string;
  executivePhone: string;
  origin: LocationValue;
  destination: LocationValue;
  serviceType: string;
  equipmentType: string;
  commodity: string;
  weightLb: string;
  lengthIn: string;
  widthIn: string;
  heightIn: string;
  packagingType: string;
  packagingQuantity: string;
  specialRequirements: string;
}

interface QuoteSummary {
  companyName: string;
  origin: string;
  destination: string;
  serviceType: string;
  equipmentType: string;
  commodity: string;
  weight: string;
  packaging: string;
  quantity: string;
}

const EMPTY_LOCATION: LocationValue = { state: "", city: "", zip: "" };

const EMPTY_FORM: QuoteFormState = {
  clientCompanyName: "",
  clientEmail: "",
  clientPhonePrefix: "",
  clientPhone: "",
  executiveName: "",
  executiveEmail: "",
  executivePhonePrefix: "",
  executivePhone: "",
  origin: EMPTY_LOCATION,
  destination: EMPTY_LOCATION,
  serviceType: "",
  equipmentType: "",
  commodity: "",
  weightLb: "",
  lengthIn: "",
  widthIn: "",
  heightIn: "",
  packagingType: "",
  packagingQuantity: "",
  specialRequirements: "",
};

const STEP_COPY: Record<QuoteStep, { title: string; subtitle: string }> = {
  contact: {
    title: "General details",
    subtitle: "Company, customer, and the person pricing this quote.",
  },
  route: {
    title: "Route and service",
    subtitle: "Pickup, delivery, equipment, and how the freight should move.",
  },
  cargo: {
    title: "Cargo specifications",
    subtitle: "Commodity, weight, packaging, and anything the load needs.",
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

function isLocationComplete(location: LocationValue): boolean {
  return Boolean(location.state && location.city && location.zip);
}

function isPositiveDecimal(value: string): boolean {
  return /^\d+(\.\d{1,2})?$/.test(value.trim()) && Number(value) > 0;
}

function areDimensionsReady(form: QuoteFormState, dimensionsRequired: boolean): boolean {
  const dimensions = [form.lengthIn.trim(), form.widthIn.trim(), form.heightIn.trim()];
  const filled = dimensions.filter(Boolean);
  if (dimensionsRequired && filled.length < 3) return false;
  if (filled.length > 0 && filled.length < 3) return false;
  return filled.every((value) => isPositiveDecimal(value));
}

function isGeneralComplete(form: QuoteFormState): boolean {
  return (
    isNamed(form.clientCompanyName, 2) &&
    isEmail(form.clientEmail) &&
    isPrefixedPhone(form.clientPhonePrefix, form.clientPhone) &&
    isNamed(form.executiveName, 2) &&
    isEmail(form.executiveEmail) &&
    isPrefixedPhone(form.executivePhonePrefix, form.executivePhone)
  );
}

function isRouteComplete(form: QuoteFormState): boolean {
  return (
    isLocationComplete(form.origin) &&
    isLocationComplete(form.destination) &&
    Boolean(form.serviceType && form.equipmentType)
  );
}

function isCargoComplete(form: QuoteFormState, dimensionsRequired: boolean): boolean {
  return (
    Boolean(form.commodity && form.packagingType) &&
    isPositiveDecimal(form.weightLb) &&
    areDimensionsReady(form, dimensionsRequired) &&
    /^\d+$/.test(form.packagingQuantity) &&
    Number(form.packagingQuantity) >= 1
  );
}

function equipmentLabel(value: string): string {
  return [...PRIMARY_EQUIPMENT, ...MORE_EQUIPMENT].find((item) => item.value === value)?.label ?? value;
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
    origin: placeWithZip(form.origin) ?? "",
    destination: placeWithZip(form.destination) ?? "",
    serviceType: form.serviceType,
    equipmentType: equipmentLabel(form.equipmentType),
    commodity: form.commodity,
    weight: `${form.weightLb.trim()} lb`,
    packaging: form.packagingType,
    quantity: form.packagingQuantity,
  };
}

export default function PublicQuotePage() {
  const [form, setForm] = useState<QuoteFormState>(EMPTY_FORM);
  const [now, setNow] = useState<Date | null>(null);
  const [states, setStates] = useState<PublicQuoteStateOption[]>([]);
  const [statesError, setStatesError] = useState<string | null>(null);
  const [statesLoading, setStatesLoading] = useState(true);
  const [originCities, setOriginCities] = useState<string[]>([]);
  const [destinationCities, setDestinationCities] = useState<string[]>([]);
  const [originZips, setOriginZips] = useState<string[]>([]);
  const [destinationZips, setDestinationZips] = useState<string[]>([]);
  const [originCitiesLoading, setOriginCitiesLoading] = useState(false);
  const [destinationCitiesLoading, setDestinationCitiesLoading] = useState(false);
  const [originZipsLoading, setOriginZipsLoading] = useState(false);
  const [destinationZipsLoading, setDestinationZipsLoading] = useState(false);
  const [equipmentExpanded, setEquipmentExpanded] = useState(false);
  const [step, setStep] = useState<QuoteStep>("contact");
  const [submitting, setSubmitting] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);
  const [created, setCreated] = useState<PublicQuoteCreated | null>(null);
  const [summary, setSummary] = useState<QuoteSummary | null>(null);
  const [copied, setCopied] = useState(false);

  const dimensionsRequired = DIMENSIONS_REQUIRED.has(form.equipmentType);
  const validUntil = now ? new Date(now.getTime() + 72 * 60 * 60 * 1000) : null;
  const originComplete = isLocationComplete(form.origin);
  const destinationComplete = isLocationComplete(form.destination);
  const routeComplete = isRouteComplete(form);
  const cargoComplete = isCargoComplete(form, dimensionsRequired);
  const contactComplete = isGeneralComplete(form);
  const quoteReady = routeComplete && cargoComplete && contactComplete;
  const stepCopy = STEP_COPY[step];
  const moreSelected = MORE_EQUIPMENT.some((item) => item.value === form.equipmentType);

  useEffect(() => {
    const tick = () => setNow(new Date());
    tick();
    const timer = window.setInterval(tick, 1000);
    return () => window.clearInterval(timer);
  }, []);

  useEffect(() => {
    let cancelled = false;
    setStatesLoading(true);
    apiListPublicQuoteStates()
      .then((rows) => {
        if (!cancelled) {
          setStates(rows);
          setStatesError(null);
        }
      })
      .catch((error: unknown) => {
        if (!cancelled) {
          setStatesError(error instanceof Error ? error.message : "Could not load locations.");
        }
      })
      .finally(() => {
        if (!cancelled) setStatesLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, []);

  useEffect(() => {
    if (!form.origin.state) {
      setOriginCities([]);
      return;
    }
    let cancelled = false;
    setOriginCitiesLoading(true);
    apiListPublicQuoteCities(form.origin.state)
      .then((rows) => {
        if (!cancelled) setOriginCities(rows);
      })
      .catch(() => {
        if (!cancelled) setOriginCities([]);
      })
      .finally(() => {
        if (!cancelled) setOriginCitiesLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [form.origin.state]);

  useEffect(() => {
    if (!form.destination.state) {
      setDestinationCities([]);
      return;
    }
    let cancelled = false;
    setDestinationCitiesLoading(true);
    apiListPublicQuoteCities(form.destination.state)
      .then((rows) => {
        if (!cancelled) setDestinationCities(rows);
      })
      .catch(() => {
        if (!cancelled) setDestinationCities([]);
      })
      .finally(() => {
        if (!cancelled) setDestinationCitiesLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [form.destination.state]);

  useEffect(() => {
    if (!form.origin.state || !form.origin.city) {
      setOriginZips([]);
      return;
    }
    let cancelled = false;
    setOriginZipsLoading(true);
    apiListPublicQuoteZips(form.origin.state, form.origin.city)
      .then((rows) => {
        if (!cancelled) setOriginZips(rows);
      })
      .catch(() => {
        if (!cancelled) setOriginZips([]);
      })
      .finally(() => {
        if (!cancelled) setOriginZipsLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [form.origin.state, form.origin.city]);

  useEffect(() => {
    if (!form.destination.state || !form.destination.city) {
      setDestinationZips([]);
      return;
    }
    let cancelled = false;
    setDestinationZipsLoading(true);
    apiListPublicQuoteZips(form.destination.state, form.destination.city)
      .then((rows) => {
        if (!cancelled) setDestinationZips(rows);
      })
      .catch(() => {
        if (!cancelled) setDestinationZips([]);
      })
      .finally(() => {
        if (!cancelled) setDestinationZipsLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [form.destination.state, form.destination.city]);

  function updateLocation(side: "origin" | "destination", patch: Partial<LocationValue>) {
    setForm((current) => ({
      ...current,
      [side]: { ...current[side], ...patch },
    }));
  }

  async function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!now || submitting || !quoteReady) return;
    const clientError = validateForm(form, dimensionsRequired);
    if (clientError) {
      setFormError(clientError);
      return;
    }
    setSubmitting(true);
    setFormError(null);
    const issuedAt = new Date();
    try {
      const result = await apiSubmitPublicQuote({
        issued_at: toOffsetIso(issuedAt),
        client_company_name: form.clientCompanyName.trim(),
        client_email: form.clientEmail.trim(),
        client_phone: composePhone(form.clientPhonePrefix, form.clientPhone),
        executive_name: form.executiveName.trim(),
        executive_email: form.executiveEmail.trim(),
        executive_phone: composePhone(form.executivePhonePrefix, form.executivePhone),
        origin_state: form.origin.state,
        origin_city: form.origin.city,
        origin_zip: form.origin.zip,
        destination_state: form.destination.state,
        destination_city: form.destination.city,
        destination_zip: form.destination.zip,
        service_type: form.serviceType,
        equipment_type: form.equipmentType,
        commodity: form.commodity,
        weight_lb: form.weightLb.trim(),
        length_in: decimalOrNull(form.lengthIn),
        width_in: decimalOrNull(form.widthIn),
        height_in: decimalOrNull(form.heightIn),
        packaging_type: form.packagingType,
        packaging_quantity: Number(form.packagingQuantity),
        special_requirements: form.specialRequirements.trim() || null,
      });
      setSummary(buildSummary(form));
      setCreated(result);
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

  return (
    <div className="qct-public relative min-h-screen overflow-hidden bg-ledger-paper pt-24 text-ledger-ink">
      <div className="pointer-events-none absolute inset-0 bg-[radial-gradient(circle,rgba(28,27,25,0.16)_1px,transparent_1px)] bg-[size:22px_22px] opacity-40" />
      <div className="pointer-events-none absolute inset-x-0 top-0 h-[28rem] bg-[radial-gradient(ellipse_at_top,rgba(253,212,2,0.22),transparent_62%)]" />
      <RouteBackdrop originLabel={shortPlace(form.origin) ?? "Pickup"} destinationLabel={shortPlace(form.destination) ?? "Delivery"} />

      <div className="relative mx-auto max-w-6xl px-4 pb-20 sm:px-6 lg:px-8">
        <div className="flex flex-col gap-6 sm:flex-row sm:items-start sm:justify-between">
          <p className="text-[11px] font-semibold uppercase tracking-[0.18em] text-ledger-mid">QUICK QUOTES</p>
          <StepNav
            current={step}
            contactComplete={contactComplete}
            routeComplete={routeComplete}
            cargoComplete={cargoComplete}
          />
        </div>

        {created && summary ? (
          <SuccessCard
            created={created}
            summary={summary}
            copied={copied}
            onCopy={copyQuoteNumber}
            onReset={resetForm}
          />
        ) : (
          <>
            <div className="mt-8 max-w-xl">
              <h1 className="font-serif text-4xl font-normal tracking-tight text-ledger-ink sm:text-5xl">
                {stepCopy.title}
              </h1>
              <p className="mt-3 text-base text-ledger-ink-2">{stepCopy.subtitle}</p>
            </div>

            <form onSubmit={onSubmit} noValidate className="mt-8 grid items-start gap-6 lg:grid-cols-[minmax(0,1fr)_300px]">
              <div className="space-y-5">
                <Reveal key={step}>
                  {step === "contact" ? (
                    <section className="rounded-xl border border-ledger-rule bg-ledger-surface p-5 shadow-[0_12px_40px_rgba(28,27,25,0.08)] sm:p-6">
                      <h2 className="font-serif text-2xl font-normal text-ledger-ink">General details</h2>
                      <p className="mt-1 text-sm text-ledger-ink-2">Company name, customer, and pricing contact.</p>
                      <div className="mt-6 grid gap-6 lg:grid-cols-2">
                        <fieldset className="space-y-4">
                          <legend className={LABEL_CLASS}>Customer</legend>
                          <TextField
                            id="client-company"
                            label="Company name"
                            value={form.clientCompanyName}
                            autoComplete="organization"
                            onChange={(value) => setForm((current) => ({ ...current, clientCompanyName: value }))}
                          />
                          <TextField
                            id="client-email"
                            label="Email"
                            type="email"
                            value={form.clientEmail}
                            autoComplete="email"
                            onChange={(value) => setForm((current) => ({ ...current, clientEmail: value }))}
                          />
                          <PhoneField
                            idPrefix="client"
                            prefix={form.clientPhonePrefix}
                            number={form.clientPhone}
                            onPrefixChange={(value) =>
                              setForm((current) => ({ ...current, clientPhonePrefix: value, clientPhone: value ? current.clientPhone : "" }))
                            }
                            onNumberChange={(value) => setForm((current) => ({ ...current, clientPhone: value.replace(/\D/g, "") }))}
                          />
                        </fieldset>
                        <fieldset className="space-y-4">
                          <legend className={LABEL_CLASS}>Pricing contact</legend>
                          <TextField
                            id="executive-name"
                            label="Name"
                            value={form.executiveName}
                            autoComplete="name"
                            onChange={(value) => setForm((current) => ({ ...current, executiveName: value }))}
                          />
                          <TextField
                            id="executive-email"
                            label="Email"
                            type="email"
                            value={form.executiveEmail}
                            autoComplete="email"
                            onChange={(value) => setForm((current) => ({ ...current, executiveEmail: value }))}
                          />
                          <PhoneField
                            idPrefix="executive"
                            prefix={form.executivePhonePrefix}
                            number={form.executivePhone}
                            onPrefixChange={(value) =>
                              setForm((current) => ({
                                ...current,
                                executivePhonePrefix: value,
                                executivePhone: value ? current.executivePhone : "",
                              }))
                            }
                            onNumberChange={(value) =>
                              setForm((current) => ({ ...current, executivePhone: value.replace(/\D/g, "") }))
                            }
                          />
                        </fieldset>
                      </div>
                      <div className="mt-5 grid gap-3 rounded-lg border border-ledger-rule-soft bg-ledger-paper px-4 py-3 text-sm text-ledger-ink sm:grid-cols-2">
                        <p>
                          <span className="block text-[11px] font-semibold uppercase tracking-[0.16em] text-ledger-ink-3">
                            Issue date
                          </span>
                          {now ? formatDateTime(now) : "—"}
                        </p>
                        <p>
                          <span className="block text-[11px] font-semibold uppercase tracking-[0.16em] text-ledger-ink-3">
                            Valid for 72 hours
                          </span>
                          {validUntil ? formatDateTime(validUntil) : "—"}
                        </p>
                      </div>
                      <StepControls showContinue continueDisabled={!contactComplete} onContinue={continueStep} />
                    </section>
                  ) : null}

                  {step === "route" ? (
                    <section className="rounded-xl border border-ledger-rule bg-ledger-surface p-5 shadow-[0_12px_40px_rgba(28,27,25,0.08)] sm:p-6">
                      <h2 className="font-serif text-2xl font-normal text-ledger-ink">Route and service</h2>
                      <p className="mt-1 text-sm text-ledger-ink-2">Pickup, delivery, equipment, and service type.</p>
                      <div className="mt-6 grid gap-5 lg:grid-cols-[1fr_auto_1fr] lg:items-start">
                    <LocationCard
                      title="Pickup"
                      idPrefix="origin"
                      value={form.origin}
                      states={states}
                      cities={originCities}
                      zips={originZips}
                      statesLoading={statesLoading}
                      citiesLoading={originCitiesLoading}
                      zipsLoading={originZipsLoading}
                      onStateChange={(state) => updateLocation("origin", { state, city: "", zip: "" })}
                      onCityChange={(city) => updateLocation("origin", { city, zip: "" })}
                      onZipChange={(zip) => updateLocation("origin", { zip })}
                    />
                    <ArrowRight className="mx-auto hidden h-5 w-5 text-ledger-ink-3 lg:mt-10 lg:block" aria-hidden="true" />
                    {originComplete ? (
                      <Reveal>
                        <LocationCard
                          title="Delivery"
                          idPrefix="destination"
                          value={form.destination}
                          states={states}
                          cities={destinationCities}
                          zips={destinationZips}
                          statesLoading={statesLoading}
                          citiesLoading={destinationCitiesLoading}
                          zipsLoading={destinationZipsLoading}
                          onStateChange={(state) => updateLocation("destination", { state, city: "", zip: "" })}
                          onCityChange={(city) => updateLocation("destination", { city, zip: "" })}
                          onZipChange={(zip) => updateLocation("destination", { zip })}
                        />
                      </Reveal>
                    ) : (
                      <div className="flex min-h-28 items-center rounded-xl border border-dashed border-ledger-rule px-4 text-sm text-ledger-ink-3">
                        Delivery opens after pickup is set.
                      </div>
                    )}
                  </div>
                  {statesError ? (
                    <p className="mt-4 text-sm text-ledger-neg" role="alert">
                      {statesError}
                    </p>
                  ) : null}

                  {destinationComplete ? (
                    <Reveal>
                      <div className="mt-6">
                        <p className={LABEL_CLASS}>Equipment</p>
                        <div className="grid grid-cols-2 gap-3 sm:grid-cols-5">
                          {PRIMARY_EQUIPMENT.map((item) => (
                            <OptionButton
                              key={item.value}
                              icon={item.icon}
                              label={item.label}
                              selected={form.equipmentType === item.value}
                              onClick={() => setForm((current) => ({ ...current, equipmentType: item.value }))}
                            />
                          ))}
                          <OptionButton
                            icon={MoreHorizontal}
                            label="More"
                            selected={equipmentExpanded || moreSelected}
                            onClick={() => setEquipmentExpanded((open) => !open)}
                          />
                        </div>
                        {equipmentExpanded || moreSelected ? (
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
                      <div className="mt-6">
                        <p className={LABEL_CLASS}>Service</p>
                        <div className="flex flex-wrap gap-2">
                          {SERVICE_TYPES.map((item) => (
                            <ChipButton
                              key={item.value}
                              icon={item.icon}
                              label={item.label}
                              selected={form.serviceType === item.value}
                              onClick={() => setForm((current) => ({ ...current, serviceType: item.value }))}
                            />
                          ))}
                        </div>
                      </div>
                    </Reveal>
                  ) : null}
                      <StepControls
                        showPrevious
                        onPrevious={previousStep}
                        showContinue
                        continueDisabled={!routeComplete}
                        onContinue={continueStep}
                      />
                    </section>
                  ) : null}

                  {step === "cargo" ? (
                    <section className="rounded-xl border border-ledger-rule bg-ledger-surface p-5 shadow-[0_12px_40px_rgba(28,27,25,0.08)] sm:p-6">
                      <h2 className="font-serif text-2xl font-normal text-ledger-ink">Cargo specifications</h2>
                      <p className="mt-1 text-sm text-ledger-ink-2">Commodity, weight, packaging, and special requirements.</p>
                      <div className="mt-6">
                      <p className={LABEL_CLASS}>Commodity</p>
                      <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
                        {COMMODITIES.map((item) => (
                          <OptionButton
                            key={item.value}
                            icon={item.icon}
                            label={item.label}
                            selected={form.commodity === item.value}
                            onClick={() => setForm((current) => ({ ...current, commodity: item.value }))}
                          />
                        ))}
                      </div>
                      <div className="mt-5 max-w-xs">
                        <TextField
                          id="weight-lb"
                          label="Weight (lb)"
                          value={form.weightLb}
                          inputMode="decimal"
                          onChange={(value) => setForm((current) => ({ ...current, weightLb: value }))}
                        />
                      </div>
                      <div className="mt-5">
                        <p className={LABEL_CLASS}>
                          Dimensions, inches{dimensionsRequired ? <span className="text-ledger-neg"> *</span> : null}
                        </p>
                        <div className="grid gap-3 sm:grid-cols-3">
                          <TextField
                            id="length-in"
                            label="Length"
                            value={form.lengthIn}
                            inputMode="decimal"
                            required={dimensionsRequired}
                            onChange={(value) => setForm((current) => ({ ...current, lengthIn: value }))}
                          />
                          <TextField
                            id="width-in"
                            label="Width"
                            value={form.widthIn}
                            inputMode="decimal"
                            required={dimensionsRequired}
                            onChange={(value) => setForm((current) => ({ ...current, widthIn: value }))}
                          />
                          <TextField
                            id="height-in"
                            label="Height"
                            value={form.heightIn}
                            inputMode="decimal"
                            required={dimensionsRequired}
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
                      </div>
                      <StepControls showPrevious onPrevious={previousStep} />
                    </section>
                  ) : null}
                </Reveal>

                {formError ? (
                  <p className="rounded-lg border border-ledger-neg bg-ledger-neg-bg px-4 py-3 text-sm text-ledger-neg" role="alert">
                    {formError}
                  </p>
                ) : null}
              </div>

              <RequestPanel
                form={form}
                currentStep={step}
                quoteReady={step === "cargo" && quoteReady}
                submitting={submitting}
                canSubmit={Boolean(now) && step === "cargo" && quoteReady}
              />
            </form>
          </>
        )}
      </div>
    </div>
  );
}

function validateForm(form: QuoteFormState, dimensionsRequired: boolean): string | null {
  if (!isLocationComplete(form.origin)) return "Select the pickup state, city, and ZIP.";
  if (!isLocationComplete(form.destination)) return "Select the delivery state, city, and ZIP.";
  if (!form.serviceType || !form.equipmentType) return "Select the equipment and service.";
  if (!form.commodity || !form.packagingType) return "Select the commodity and packaging.";
  if (!isPositiveDecimal(form.weightLb)) return "Enter the total weight in pounds.";
  if (!areDimensionsReady(form, dimensionsRequired)) {
    return dimensionsRequired
      ? "Dimensions are required for Dry van, Flatbed, and Step deck."
      : "Enter length, width, and height together.";
  }
  if (!/^\d+$/.test(form.packagingQuantity) || Number(form.packagingQuantity) < 1) {
    return "Enter the packaging quantity.";
  }
  if (!isGeneralComplete(form)) return "Select a country code and complete the customer and pricing contact.";
  return null;
}

function StepNav({
  current,
  contactComplete,
  routeComplete,
  cargoComplete,
}: {
  current: QuoteStep;
  contactComplete: boolean;
  routeComplete: boolean;
  cargoComplete: boolean;
}) {
  const done: Record<QuoteStep, boolean> = {
    contact: contactComplete,
    route: routeComplete,
    cargo: cargoComplete,
  };
  return (
    <ol className="flex flex-wrap items-center gap-4">
      {STEPS.map((step, index) => {
        const active = step.id === current;
        const complete = done[step.id];
        return (
          <li key={step.id} className="flex items-center gap-2">
            <span
              className={`flex h-7 w-7 items-center justify-center rounded-full text-xs font-bold ${
                active
                  ? "bg-quick-yellow text-[#141414]"
                  : complete
                    ? "bg-ledger-ink text-white"
                    : "border border-ledger-rule bg-ledger-surface text-ledger-ink-3"
              }`}
            >
              {complete && !active ? <Check className="h-3.5 w-3.5" aria-hidden="true" /> : index + 1}
            </span>
            <span className={`text-sm font-semibold ${active || complete ? "text-ledger-ink" : "text-ledger-ink-3"}`}>
              {step.label}
            </span>
          </li>
        );
      })}
    </ol>
  );
}

function RouteBackdrop({ originLabel, destinationLabel }: { originLabel: string; destinationLabel: string }) {
  return (
    <div className="pointer-events-none absolute inset-x-0 top-20 hidden h-64 lg:block" aria-hidden="true">
      <svg viewBox="0 0 1200 240" className="h-full w-full">
        <path
          d="M660 160 C 800 160, 880 52, 1040 58"
          fill="none"
          stroke="#D9A800"
          strokeWidth="3"
          strokeDasharray="1.5 10"
          strokeLinecap="round"
        />
        <circle cx="660" cy="160" r="7" fill="#1C1B19" />
        <circle cx="1040" cy="58" r="7" fill="#1C1B19" />
      </svg>
      <p className="absolute right-[46.5%] top-[62%] text-sm font-semibold text-ledger-ink-2">{originLabel}</p>
      <p className="absolute right-[4%] top-[18%] text-sm font-semibold text-ledger-ink-2">{destinationLabel}</p>
    </div>
  );
}

function RequestPanel({
  form,
  currentStep,
  quoteReady,
  submitting,
  canSubmit,
}: {
  form: QuoteFormState;
  currentStep: QuoteStep;
  quoteReady: boolean;
  submitting: boolean;
  canSubmit: boolean;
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
    form.commodity || null,
    form.weightLb.trim() ? `${form.weightLb.trim()} lb` : null,
    form.packagingType ? `${form.packagingType}${form.packagingQuantity ? ` · ${form.packagingQuantity}` : ""}` : null,
    form.clientCompanyName.trim() || null,
  ].filter((item): item is string => Boolean(item));

  return (
    <aside className="h-fit rounded-xl bg-quick-yellow p-5 text-[#141414] shadow-[0_18px_44px_rgba(28,27,25,0.14)] lg:sticky lg:top-24">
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
        <button type="submit" className="mt-6 flex w-full items-center justify-center gap-2 rounded-md bg-[#141414] px-5 py-3 text-sm font-semibold text-white transition hover:bg-black disabled:cursor-not-allowed disabled:opacity-50" disabled={submitting || !canSubmit}>
          {submitting ? "Saving quote…" : "Submit quote"}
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
  onCopy,
  onReset,
}: {
  created: PublicQuoteCreated;
  summary: QuoteSummary;
  copied: boolean;
  onCopy: () => void;
  onReset: () => void;
}) {
  const rows = [
    ["Company name", summary.companyName],
    ["Origin", summary.origin],
    ["Destination", summary.destination],
    ["Service type", summary.serviceType],
    ["Equipment type", summary.equipmentType],
    ["Commodity", summary.commodity],
    ["Weight", summary.weight],
    ["Packaging", summary.packaging],
    ["Quantity", summary.quantity],
  ] as const;

  return (
    <section className="mt-10 animate-slide-up rounded-xl border border-t-[3px] border-ledger-rule border-t-quick-yellow bg-ledger-surface p-6 shadow-[0_12px_40px_rgba(28,27,25,0.08)] sm:p-8" aria-live="polite">
      <div className="flex h-12 w-12 items-center justify-center rounded-full bg-quick-yellow text-[#141414]">
        <Check className="h-6 w-6" aria-hidden="true" />
      </div>
      <h2 className="mt-4 font-serif text-3xl font-normal text-ledger-ink">Your quote is in</h2>
      <p className="mt-2 text-sm text-ledger-ink-2">
        Valid for 72 hours, until {formatDateTime(new Date(created.valid_until))}.
      </p>
      <div className="mt-6 flex flex-wrap items-center gap-3">
        <p className="text-3xl font-semibold tabular-nums tracking-tight text-ledger-ink">{created.quote_number}</p>
        <button type="button" onClick={onCopy} className="inline-flex items-center gap-2 rounded-md border border-ledger-rule bg-ledger-surface px-3 py-2 text-xs font-semibold text-ledger-ink transition hover:border-ledger-ink">
          <Copy className="h-3.5 w-3.5" aria-hidden="true" />
          {copied ? "Copied" : "Copy number"}
        </button>
      </div>
      <dl className="mt-8 grid gap-4 sm:grid-cols-2">
        {rows.map(([label, value]) => (
          <div key={label}>
            <dt className="text-[11px] font-semibold uppercase tracking-[0.16em] text-ledger-ink-3">{label}</dt>
            <dd className="mt-1 text-sm text-ledger-ink">{value}</dd>
          </div>
        ))}
      </dl>
      <div className="mt-8 flex flex-col-reverse gap-3 sm:flex-row">
        <Link href="/" className={SECONDARY_BUTTON_CLASS}>
          Back to home
        </Link>
        <button type="button" onClick={onReset} className={PRIMARY_BUTTON_CLASS}>
          Start another quote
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

function LocationCard({
  title,
  idPrefix,
  value,
  states,
  cities,
  zips,
  statesLoading,
  citiesLoading,
  zipsLoading,
  onStateChange,
  onCityChange,
  onZipChange,
}: {
  title: string;
  idPrefix: string;
  value: LocationValue;
  states: PublicQuoteStateOption[];
  cities: string[];
  zips: string[];
  statesLoading: boolean;
  citiesLoading: boolean;
  zipsLoading: boolean;
  onStateChange: (state: string) => void;
  onCityChange: (city: string) => void;
  onZipChange: (zip: string) => void;
}) {
  const summary = placeWithZip(value);
  return (
    <div>
      <p className={LABEL_CLASS}>{title}</p>
      <div className="flex items-center gap-2 rounded-lg border border-ledger-rule bg-ledger-paper px-3 py-3">
        <MapPin className="h-4 w-4 shrink-0 text-ledger-mid" aria-hidden="true" />
        <span className="truncate text-sm font-medium text-ledger-ink">{summary ?? "Select a location"}</span>
      </div>
      <div className="mt-3 space-y-2">
        <SelectField
          id={`${idPrefix}-state`}
          label="State"
          value={value.state}
          disabled={statesLoading}
          placeholder={statesLoading ? "Loading states…" : "State"}
          options={states.map((state) => ({ value: state.code, label: `${state.name} (${state.code})` }))}
          onChange={onStateChange}
        />
        <SelectField
          id={`${idPrefix}-city`}
          label="City"
          value={value.city}
          disabled={!value.state || citiesLoading}
          placeholder={!value.state ? "City" : citiesLoading ? "Loading cities…" : "City"}
          options={cities.map((city) => ({ value: city, label: city }))}
          onChange={onCityChange}
        />
        <SelectField
          id={`${idPrefix}-zip`}
          label="ZIP code"
          value={value.zip}
          disabled={!value.city || zipsLoading}
          placeholder={!value.city ? "ZIP code" : zipsLoading ? "Loading ZIP codes…" : "ZIP code"}
          options={zips.map((zip) => ({ value: zip, label: zip }))}
          onChange={onZipChange}
        />
      </div>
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
          ? "border-[#141414] bg-quick-yellow text-[#141414]"
          : "border-ledger-rule bg-ledger-surface text-ledger-ink hover:-translate-y-0.5 hover:border-quick-yellow hover:shadow-[0_0_0_1px_#FDD402,0_10px_22px_rgba(28,27,25,0.1)]"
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
          ? "border-[#141414] bg-quick-yellow text-[#141414]"
          : "border-ledger-rule bg-ledger-surface text-ledger-ink hover:border-quick-yellow hover:shadow-[0_0_0_1px_#FDD402]"
      }`}
    >
      <Icon className="h-4 w-4" aria-hidden="true" />
      {label}
    </button>
  );
}

function StepControls({
  showPrevious = false,
  onPrevious,
  showContinue = false,
  continueDisabled = false,
  onContinue,
}: {
  showPrevious?: boolean;
  onPrevious?: () => void;
  showContinue?: boolean;
  continueDisabled?: boolean;
  onContinue?: () => void;
}) {
  return (
    <div className={`mt-6 flex flex-col-reverse gap-3 sm:flex-row sm:items-center ${showContinue ? "sm:justify-between" : ""}`}>
      {showPrevious && onPrevious ? (
        <button type="button" onClick={onPrevious} className={SECONDARY_BUTTON_CLASS}>
          <ArrowLeft className="h-4 w-4" aria-hidden="true" />
          Back
        </button>
      ) : null}
      {showContinue && onContinue ? (
        <button
          type="button"
          onClick={onContinue}
          disabled={continueDisabled}
          className={`${PRIMARY_BUTTON_CLASS} disabled:cursor-not-allowed disabled:opacity-40`}
        >
          Continue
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
  onPrefixChange,
  onNumberChange,
}: {
  idPrefix: string;
  prefix: string;
  number: string;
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
        <span className="text-ledger-neg"> *</span>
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
            <div className="absolute z-30 mt-2 w-full min-w-[16rem] overflow-hidden rounded-lg border border-ledger-rule bg-ledger-surface shadow-[0_18px_44px_rgba(28,27,25,0.18)]">
              <input
                type="search"
                value={query}
                placeholder="Search country or code"
                className="w-full border-b border-ledger-rule bg-transparent px-3 py-2 text-sm text-ledger-ink outline-none placeholder:text-ledger-ink-3"
                onChange={(event) => setQuery(event.target.value)}
              />
              <ul role="listbox" aria-label="Country calling codes" className="max-h-64 overflow-y-auto py-1">
                {matches.map((item) => (
                  <li key={item.iso}>
                    <button
                      type="button"
                      role="option"
                      aria-selected={item.iso === prefix}
                      className="flex w-full items-center gap-2 px-3 py-2 text-left text-sm text-ledger-ink hover:bg-ledger-neutral-bg"
                      onClick={() => {
                        onPrefixChange(item.iso);
                        setOpen(false);
                        setQuery("");
                      }}
                    >
                      <CountryFlag iso={item.iso} />
                      <span className="min-w-0 flex-1 truncate">{item.name}</span>
                      <span className="tabular-nums text-ledger-ink-2">+{item.dial}</span>
                    </button>
                  </li>
                ))}
                {matches.length === 0 ? (
                  <li className="px-3 py-2 text-sm text-ledger-ink-3">No countries match.</li>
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
}: {
  id: string;
  label: string;
  value: string;
  onChange: (value: string) => void;
  type?: string;
  autoComplete?: string;
  inputMode?: "text" | "decimal" | "numeric" | "tel" | "email";
  required?: boolean;
}) {
  return (
    <div>
      <label className={LABEL_CLASS} htmlFor={id}>
        {label}
        {required ? <span className="text-ledger-neg"> *</span> : null}
      </label>
      <input
        id={id}
        type={type}
        value={value}
        autoComplete={autoComplete}
        inputMode={inputMode}
        className={FIELD_CLASS}
        onChange={(event) => onChange(event.target.value)}
      />
    </div>
  );
}

function SelectField({
  id,
  label,
  value,
  placeholder,
  options,
  onChange,
  disabled = false,
}: {
  id: string;
  label: string;
  value: string;
  placeholder: string;
  options: Array<{ value: string; label: string }>;
  onChange: (value: string) => void;
  disabled?: boolean;
}) {
  return (
    <div>
      <label className="sr-only" htmlFor={id}>
        {label}
      </label>
      <select
        id={id}
        value={value}
        disabled={disabled}
        className={`${FIELD_CLASS} disabled:cursor-not-allowed disabled:opacity-50`}
        onChange={(event) => onChange(event.target.value)}
      >
        <option value="">{placeholder}</option>
        {options.map((option) => (
          <option key={option.value} value={option.value}>
            {option.label}
          </option>
        ))}
      </select>
    </div>
  );
}

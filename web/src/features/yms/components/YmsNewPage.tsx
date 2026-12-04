"use client";

import { useEffect, useMemo, useState, type FormEvent } from "react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { DockTimeStepper } from "@/features/yms/components/DockTimeStepper";
import {
  useAvailableSlots,
  useClients,
  useCreateAppointment,
  useCreateRequest,
  useDocks,
  useSites,
} from "@/features/yms/hooks/useYms";
import { todayInSiteZone } from "@/features/yms/model/format";
import { YmsApiError } from "@/features/yms/model/types";
import { useAuth } from "@/context/AuthContext";
import { useTranslation } from "@/i18n/LanguageProvider";
import { Button } from "@/shared/ui/button";
import { Field, TextArea, TextField } from "@/shared/ui/field";
import { PageHeader } from "@/shared/ui/page-header";
import { SegmentedControl } from "@/shared/ui/segmented-control";
import { cabinaFocus } from "@/shared/ui/kpi-card";
import { EmptyState, ErrorState } from "@/shared/ui/state-message";

const DURATION_PRESETS = Array.from({ length: 32 }, (_, index) => (index + 1) * 15);
const REF_TYPES = ["asn", "po", "bl", "booking", "container"] as const;

type RefRow = { type: (typeof REF_TYPES)[number]; value: string };

function isEmail(value: string): boolean {
  return /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(value);
}

export function YmsNewPage() {
  const { t, locale } = useTranslation();
  const { hasFeature, user } = useAuth();
  const router = useRouter();
  const searchParams = useSearchParams();
  const isClient = user?.userType === "client";
  const canConfirm = hasFeature("yms", "create_confirmed", { write: true });
  const canRequest = hasFeature("yms", "create_request", { write: true });

  const sitesQuery = useSites();
  const sites = useMemo(() => sitesQuery.data ?? [], [sitesQuery.data]);
  const [mode, setMode] = useState<"request" | "confirmed">(canConfirm && !isClient ? "confirmed" : "request");
  const [siteId, setSiteId] = useState<number | null>(
    searchParams.get("site_id") ? Number(searchParams.get("site_id")) : null,
  );
  const [clientId, setClientId] = useState<number | null>(null);
  const [day, setDay] = useState<string | null>(searchParams.get("date"));
  const [duration, setDuration] = useState(60);
  const [customDuration, setCustomDuration] = useState("");
  const [startAt, setStartAt] = useState<string | null>(null);
  const [dockId, setDockId] = useState<number | null>(null);
  const [refs, setRefs] = useState<RefRow[]>([{ type: "asn", value: "" }]);
  const [emails, setEmails] = useState<string[]>([]);
  const [emailDraft, setEmailDraft] = useState("");
  const [carrier, setCarrier] = useState("");
  const [vehicleType, setVehicleType] = useState("");
  const [container, setContainer] = useState("");
  const [plate, setPlate] = useState("");
  const [driverName, setDriverName] = useState("");
  const [driverPhone, setDriverPhone] = useState("");
  const [pallets, setPallets] = useState("");
  const [cartons, setCartons] = useState("");
  const [notes, setNotes] = useState("");
  const [formError, setFormError] = useState<string | null>(null);
  const [fieldErrors, setFieldErrors] = useState<Record<string, string>>({});

  const selectedSite = sites.find((site) => site.id === siteId) ?? null;
  const clientsQuery = useClients(!isClient);
  const docksQuery = useDocks(siteId, mode === "confirmed" && !isClient);
  const usingCustomDuration = customDuration.trim() !== "";
  const effectiveDuration = usingCustomDuration ? Number(customDuration) : duration;

  const slotsQuery = useAvailableSlots(siteId, day, effectiveDuration, Boolean(siteId && day));
  const createRequest = useCreateRequest();
  const createAppointment = useCreateAppointment();

  useEffect(() => {
    if (sites.length === 0) return;
    if (siteId == null || !sites.some((site) => site.id === siteId)) setSiteId(sites[0].id);
  }, [sites, siteId]);

  useEffect(() => {
    if (!selectedSite) return;
    setDay((current) => current ?? todayInSiteZone(selectedSite.timezone));
  }, [selectedSite]);

  useEffect(() => {
    setStartAt(null);
    setDockId(null);
  }, [siteId, day, effectiveDuration]);

  const selectedSlot = useMemo(
    () => (slotsQuery.data ?? []).find((slot) => slot.start_at === startAt) ?? null,
    [slotsQuery.data, startAt],
  );

  const dockOptions = useMemo(() => {
    const docks = docksQuery.data ?? [];
    const ids = new Set(selectedSlot?.dock_ids ?? []);
    return docks.filter((dock) => dock.kind !== "ramp" && ids.has(dock.id));
  }, [docksQuery.data, selectedSlot]);

  const rampOption = useMemo(() => {
    const docks = docksQuery.data ?? [];
    const rampIds = new Set(selectedSlot?.ramp_ids ?? []);
    return docks.find((dock) => dock.kind === "ramp" && rampIds.has(dock.id)) ?? null;
  }, [docksQuery.data, selectedSlot]);

  const confirmedDockChoices = useMemo(() => {
    const choices = [...dockOptions];
    if (rampOption) choices.push(rampOption);
    return choices;
  }, [dockOptions, rampOption]);

  useEffect(() => {
    if (mode !== "confirmed") return;
    if (dockId != null && confirmedDockChoices.some((dock) => dock.id === dockId)) return;
    setDockId(confirmedDockChoices[0]?.id ?? null);
  }, [confirmedDockChoices, dockId, mode]);

  if (!canRequest && !canConfirm) {
    return (
      <div data-theme="cabina" className="-m-3 min-h-full bg-cabina-bg p-4 font-plex sm:-m-5 sm:p-5">
        <EmptyState title={t("yms.form.noPermissionTitle")} detail={t("yms.form.noPermission")} />
      </div>
    );
  }

  function addEmail() {
    const value = emailDraft.trim();
    if (!value) return;
    if (!isEmail(value)) {
      setFieldErrors((prev) => ({ ...prev, email: t("yms.form.invalidEmail") }));
      return;
    }
    if (!emails.includes(value)) setEmails((prev) => [...prev, value]);
    setEmailDraft("");
    setFieldErrors((prev) => {
      const next = { ...prev };
      delete next.email;
      return next;
    });
  }

  async function onSubmit(event: FormEvent) {
    event.preventDefault();
    setFormError(null);
    const errors: Record<string, string> = {};
    if (!siteId) errors.site = t("yms.form.required");
    if (!isClient && !clientId) errors.client = t("yms.form.required");
    if (!day) errors.day = t("yms.form.required");
    if (!startAt) errors.start = t("yms.form.required");
    if (effectiveDuration < 15 || effectiveDuration % 15 !== 0) {
      errors.duration = t("yms.form.durationStep");
    }
    if (mode === "confirmed" && !dockId) errors.dock = t("yms.form.required");
    setFieldErrors(errors);
    if (Object.keys(errors).length) return;

    const body = {
      site_id: siteId!,
      client_id: isClient ? undefined : clientId,
      start_at: startAt!,
      duration_minutes: effectiveDuration,
      references: refs
        .map((row) => ({ type: row.type, value: row.value.trim() }))
        .filter((row) => row.value.length > 0),
      notify_emails: emails,
      notes: notes.trim() || null,
      carrier: carrier.trim() || null,
      vehicle_type: vehicleType.trim() || null,
      container_or_trailer: container.trim() || null,
      plate: plate.trim() || null,
      driver_name: driverName.trim() || null,
      driver_phone: driverPhone.trim() || null,
      expected_pallets: pallets.trim() === "" ? null : Number(pallets),
      expected_cartons: cartons.trim() === "" ? null : Number(cartons),
      suggested_dock_id: mode === "confirmed" ? dockId : null,
    };

    try {
      const created =
        mode === "confirmed"
          ? await createAppointment.mutateAsync(body)
          : await createRequest.mutateAsync(body);
      router.push(
        `/platform/warehouse/yms?site_id=${created.site_id}&date=${day}&apt=${encodeURIComponent(created.number)}`,
      );
    } catch (error) {
      if (error instanceof YmsApiError) {
        setFormError(error.detail);
        if (error.status === 409) void slotsQuery.refetch();
        return;
      }
      setFormError(t("yms.form.submitError"));
    }
  }

  const busy = createRequest.isPending || createAppointment.isPending;
  const tz = selectedSite?.timezone ?? "America/New_York";

  return (
    <div data-theme="cabina" className="-m-3 min-h-full bg-cabina-bg p-4 font-plex text-cabina-t1 sm:-m-5 sm:p-5 lg:-m-6 lg:p-6">
      <p className="mb-1 text-[11px] font-semibold uppercase tracking-[0.14em] text-cabina-t2">
        {t("yms.kicker")}
      </p>
      <PageHeader
        title={t("yms.form.title")}
        subtitle={isClient ? t("yms.form.clientLead") : t("yms.form.staffLead")}
        actions={
          <Link href="/platform/warehouse/yms">
            <Button variant="secondary">{t("yms.form.back")}</Button>
          </Link>
        }
      />

      {!isClient && canConfirm && canRequest ? (
        <div className="mb-4">
          <SegmentedControl
            label={t("yms.form.mode")}
            value={mode}
            options={[
              { id: "request", label: t("yms.form.modeRequest") },
              { id: "confirmed", label: t("yms.form.modeConfirmed") },
            ]}
            onChange={(id) => setMode(id as "request" | "confirmed")}
          />
        </div>
      ) : null}

      {isClient ? (
        <p className="mb-4 rounded-lg border border-cabina-b1 bg-cabina-s1 px-3 py-2 text-[13px] text-cabina-t2">
          {t("yms.form.clientLead")}
        </p>
      ) : null}

      {sitesQuery.error ? (
        <ErrorState
          title={t("yms.form.loadError")}
          detail={sitesQuery.error instanceof Error ? sitesQuery.error.message : t("yms.form.loadError")}
          retryLabel={t("yms.retry")}
          onRetry={() => void sitesQuery.refetch()}
        />
      ) : null}

      <form onSubmit={onSubmit} className="grid gap-4 lg:grid-cols-[1fr_320px]">
        <div className="space-y-4 rounded-xl border border-cabina-b1 bg-cabina-s1 p-4 shadow-card">
          <Field id="yms-site" label={t("yms.form.site")} required error={fieldErrors.site}>
            {sites.length <= 2 ? (
              <SegmentedControl
                label={t("yms.form.site")}
                value={String(siteId ?? "")}
                options={sites.map((site) => ({ id: String(site.id), label: site.name }))}
                onChange={(id) => setSiteId(Number(id))}
              />
            ) : (
              <select
                id="yms-site"
                value={siteId ?? ""}
                onChange={(event) => setSiteId(Number(event.target.value))}
                className={`h-8 w-full rounded-lg border border-cabina-b2 bg-cabina-s1 px-3 text-[13px] ${cabinaFocus}`}
              >
                {sites.map((site) => (
                  <option key={site.id} value={site.id}>
                    {site.name}
                  </option>
                ))}
              </select>
            )}
          </Field>

          {!isClient ? (
            <Field id="yms-client" label={t("yms.form.client")} required error={fieldErrors.client}>
              <select
                id="yms-client"
                value={clientId ?? ""}
                onChange={(event) => setClientId(Number(event.target.value))}
                className={`h-8 w-full rounded-lg border border-cabina-b2 bg-cabina-s1 px-3 text-[13px] ${cabinaFocus}`}
              >
                <option value="">—</option>
                {(clientsQuery.data ?? []).map((client) => (
                  <option key={client.id} value={client.id}>
                    {client.name}
                  </option>
                ))}
              </select>
            </Field>
          ) : null}

          <div className="grid gap-3 sm:grid-cols-2">
            <Field id="yms-day" label={t("yms.form.date")} required error={fieldErrors.day}>
              <TextField
                id="yms-day"
                type="date"
                value={day ?? ""}
                onChange={(event) => setDay(event.target.value)}
                error={Boolean(fieldErrors.day)}
              />
            </Field>
            <Field id="yms-duration" label={t("yms.form.duration")} required error={fieldErrors.duration} hint={t("yms.form.durationHint")}>
              <select
                id="yms-duration"
                value={usingCustomDuration ? "custom" : String(duration)}
                onChange={(event) => {
                  if (event.target.value === "custom") {
                    setCustomDuration("495");
                    return;
                  }
                  setCustomDuration("");
                  setDuration(Number(event.target.value));
                }}
                className={`h-8 w-full rounded-lg border border-cabina-b2 bg-cabina-s1 px-3 text-[13px] ${cabinaFocus}`}
              >
                {DURATION_PRESETS.map((mins) => (
                  <option key={mins} value={mins}>
                    {mins < 60
                      ? `${mins} min`
                      : mins % 60 === 0
                        ? `${mins / 60} h`
                        : `${Math.floor(mins / 60)} h ${mins % 60} min`}
                  </option>
                ))}
                <option value="custom">{t("yms.form.durationCustom")}</option>
              </select>
              {usingCustomDuration ? (
                <TextField
                  className="mt-2"
                  type="number"
                  min={495}
                  step={15}
                  value={customDuration}
                  onChange={(event) => setCustomDuration(event.target.value)}
                  aria-label={t("yms.form.durationCustom")}
                />
              ) : null}
            </Field>
          </div>

          <DockTimeStepper
            id="yms-start"
            label={t("yms.form.startTime")}
            slots={slotsQuery.data ?? []}
            value={startAt}
            timeZone={tz}
            locale={locale}
            emptyLabel={t("yms.form.noSlots")}
            error={fieldErrors.start}
            onChange={setStartAt}
          />

          {mode === "confirmed" ? (
            <Field id="yms-dock" label={t("yms.form.dock")} required error={fieldErrors.dock}>
              <select
                id="yms-dock"
                value={dockId ?? ""}
                onChange={(event) => setDockId(Number(event.target.value))}
                className={`h-8 w-full rounded-lg border border-cabina-b2 bg-cabina-s1 px-3 text-[13px] ${cabinaFocus}`}
              >
                <option value="">—</option>
                {dockOptions.map((dock) => (
                  <option key={dock.id} value={dock.id}>
                    {dock.code} · {dock.name}
                  </option>
                ))}
                {rampOption ? (
                  <option key={rampOption.id} value={rampOption.id}>
                    {t("yms.form.rampOversized")}
                  </option>
                ) : null}
              </select>
            </Field>
          ) : null}

          <div>
            <p className="mb-2 text-[13px] font-semibold text-cabina-t2">{t("yms.form.references")}</p>
            <div className="space-y-2">
              {refs.map((row, index) => (
                <div key={index} className="grid grid-cols-[120px_1fr_auto] gap-2">
                  <select
                    value={row.type}
                    onChange={(event) =>
                      setRefs((prev) =>
                        prev.map((item, i) =>
                          i === index
                            ? { ...item, type: event.target.value as RefRow["type"] }
                            : item,
                        ),
                      )
                    }
                    className={`h-8 rounded-lg border border-cabina-b2 bg-cabina-s1 px-2 text-[13px] ${cabinaFocus}`}
                  >
                    {REF_TYPES.map((type) => (
                      <option key={type} value={type}>
                        {type.toUpperCase()}
                      </option>
                    ))}
                  </select>
                  <TextField
                    value={row.value}
                    onChange={(event) =>
                      setRefs((prev) =>
                        prev.map((item, i) => (i === index ? { ...item, value: event.target.value } : item)),
                      )
                    }
                    placeholder={t("yms.form.referenceValue")}
                  />
                  <Button
                    type="button"
                    variant="ghost"
                    onClick={() => setRefs((prev) => prev.filter((_, i) => i !== index))}
                    disabled={refs.length === 1}
                  >
                    ×
                  </Button>
                </div>
              ))}
              <Button type="button" variant="secondary" onClick={() => setRefs((prev) => [...prev, { type: "asn", value: "" }])}>
                {t("yms.form.addReference")}
              </Button>
            </div>
          </div>

          <div>
            <p className="mb-2 text-[13px] font-semibold text-cabina-t2">{t("yms.form.emails")}</p>
            <div className="mb-2 flex flex-wrap gap-1.5">
              {emails.map((email) => (
                <button
                  key={email}
                  type="button"
                  className={`rounded-md border border-cabina-b2 bg-cabina-s2 px-2 py-1 text-[12px] ${cabinaFocus}`}
                  onClick={() => setEmails((prev) => prev.filter((item) => item !== email))}
                >
                  {email} ×
                </button>
              ))}
            </div>
            <div className="flex gap-2">
              <TextField
                value={emailDraft}
                onChange={(event) => setEmailDraft(event.target.value)}
                onKeyDown={(event) => {
                  if (event.key === "Enter") {
                    event.preventDefault();
                    addEmail();
                  }
                }}
                placeholder={t("yms.form.emailPlaceholder")}
                error={Boolean(fieldErrors.email)}
              />
              <Button type="button" variant="secondary" onClick={addEmail}>
                {t("yms.form.addEmail")}
              </Button>
            </div>
            {fieldErrors.email ? <p className="mt-1 text-[13px] text-cabina-neg">{fieldErrors.email}</p> : null}
          </div>

          <div className="grid gap-3 sm:grid-cols-2">
            <Field id="yms-carrier" label={t("yms.form.carrier")}>
              <TextField id="yms-carrier" value={carrier} onChange={(e) => setCarrier(e.target.value)} />
            </Field>
            <Field id="yms-vehicle" label={t("yms.form.vehicleType")}>
              <TextField id="yms-vehicle" value={vehicleType} onChange={(e) => setVehicleType(e.target.value)} />
            </Field>
            <Field id="yms-container" label={t("yms.form.container")}>
              <TextField id="yms-container" value={container} onChange={(e) => setContainer(e.target.value)} />
            </Field>
            <Field id="yms-plate" label={t("yms.form.plate")}>
              <TextField id="yms-plate" value={plate} onChange={(e) => setPlate(e.target.value)} />
            </Field>
            <Field id="yms-driver" label={t("yms.form.driverName")}>
              <TextField id="yms-driver" value={driverName} onChange={(e) => setDriverName(e.target.value)} />
            </Field>
            <Field id="yms-phone" label={t("yms.form.driverPhone")}>
              <TextField id="yms-phone" value={driverPhone} onChange={(e) => setDriverPhone(e.target.value)} />
            </Field>
            <Field id="yms-pallets" label={t("yms.form.pallets")}>
              <TextField id="yms-pallets" type="number" min={0} value={pallets} onChange={(e) => setPallets(e.target.value)} />
            </Field>
            <Field id="yms-cartons" label={t("yms.form.cartons")}>
              <TextField id="yms-cartons" type="number" min={0} value={cartons} onChange={(e) => setCartons(e.target.value)} />
            </Field>
          </div>

          <Field id="yms-notes" label={t("yms.form.notes")}>
            <TextArea id="yms-notes" value={notes} onChange={(e) => setNotes(e.target.value)} rows={3} />
          </Field>
        </div>

        <aside className="h-fit space-y-3 rounded-xl border border-cabina-b1 bg-cabina-s1 p-4 shadow-card">
          <h3 className="text-[13.5px] font-semibold text-cabina-t1">{t("yms.form.summary")}</h3>
          <dl className="space-y-2 text-[12.5px]">
            <div>
              <dt className="text-cabina-t2">{t("yms.form.site")}</dt>
              <dd className="font-medium text-cabina-t1">{selectedSite?.name ?? "—"}</dd>
            </div>
            <div>
              <dt className="text-cabina-t2">{t("yms.form.date")}</dt>
              <dd className="font-medium text-cabina-t1">{day ?? "—"}</dd>
            </div>
            <div>
              <dt className="text-cabina-t2">{t("yms.form.duration")}</dt>
              <dd className="font-medium text-cabina-t1">{effectiveDuration} min</dd>
            </div>
          </dl>
          {formError ? (
            <p className="rounded-lg border border-cabina-neg/30 bg-[var(--wash-hot)] px-3 py-2 text-[13px] text-cabina-neg" role="alert">
              {formError}
            </p>
          ) : null}
          <Button type="submit" variant="primary" className="w-full" busy={busy} size="lg">
            {mode === "confirmed" ? t("yms.form.submitConfirmed") : t("yms.form.submitRequest")}
          </Button>
        </aside>
      </form>
    </div>
  );
}

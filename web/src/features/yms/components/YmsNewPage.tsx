"use client";

import { useEffect, useMemo, useState, type FormEvent } from "react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { DockTimeStepper } from "@/features/yms/components/DockTimeStepper";
import { ReceivingFields, type ReceivingValue } from "@/features/yms/components/ReceivingFields";
import { YmsCatalogGate } from "@/features/yms/components/YmsCatalogGate";
import {
  useAvailableEnds,
  useAvailableSlots,
  useClients,
  useCreateRequest,
  useSites,
  useYmsMe,
} from "@/features/yms/hooks/useYms";
import { formatSiteTime, siteClockTime, todayInSiteZone } from "@/features/yms/model/format";
import { YmsApiError, type CreateAppointmentBody } from "@/features/yms/model/types";
import { useAuth } from "@/context/AuthContext";
import { useTranslation } from "@/i18n/LanguageProvider";
import { Button } from "@/shared/ui/button";
import { Field, TextArea, TextField } from "@/shared/ui/field";
import { PageHeader } from "@/shared/ui/page-header";
import { SegmentedControl } from "@/shared/ui/segmented-control";
import { cabinaFocus } from "@/shared/ui/kpi-card";
import { EmptyState } from "@/shared/ui/state-message";

const DEFAULT_MIN_APPOINTMENT = 30;
const REF_TYPES = ["asn", "bl", "container", "po"] as const;
const REF_LABELS: Record<(typeof REF_TYPES)[number], string> = {
  asn: "ASN",
  bl: "BOL",
  container: "CONTAINER",
  po: "PO",
};

type RefRow = { type: (typeof REF_TYPES)[number]; value: string };

function isEmail(value: string): boolean {
  return /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(value);
}

export function YmsNewPage() {
  const { t, locale } = useTranslation();
  const { hasFeature, user } = useAuth();
  const router = useRouter();
  const searchParams = useSearchParams();
  const canRequest = hasFeature("yms", "create_request", { write: true });

  const sitesQuery = useSites();
  const sites = useMemo(() => sitesQuery.data ?? [], [sitesQuery.data]);
  const meQuery = useYmsMe();
  const isClient = meQuery.data ? meQuery.data.is_client : user?.userType === "client";
  const clientsQuery = useClients(!meQuery.isPending && !isClient);

  const [siteId, setSiteId] = useState<number | null>(
    searchParams.get("site_id") ? Number(searchParams.get("site_id")) : null,
  );
  const [clientId, setClientId] = useState<number | null>(null);
  const [day, setDay] = useState<string | null>(searchParams.get("date"));
  const [pendingStart, setPendingStart] = useState<string | null>(searchParams.get("start"));
  const [startAt, setStartAt] = useState<string | null>(null);
  const [endAt, setEndAt] = useState<string | null>(null);
  const [refs, setRefs] = useState<RefRow[]>([{ type: "asn", value: "" }]);
  const [receiving, setReceiving] = useState<ReceivingValue>({
    receivingType: "",
    materialType: "",
    quantity: "",
  });
  const [emails, setEmails] = useState<string[]>([]);
  const [emailDraft, setEmailDraft] = useState("");
  const [carrier, setCarrier] = useState("");
  const [vehicleType, setVehicleType] = useState("");
  const [container, setContainer] = useState("");
  const [plate, setPlate] = useState("");
  const [driverName, setDriverName] = useState("");
  const [driverPhone, setDriverPhone] = useState("");
  const [notes, setNotes] = useState("");
  const [formError, setFormError] = useState<string | null>(null);
  const [fieldErrors, setFieldErrors] = useState<Record<string, string>>({});

  const selectedSite = sites.find((site) => site.id === siteId) ?? null;
  const minDuration = selectedSite?.min_appointment_minutes ?? DEFAULT_MIN_APPOINTMENT;
  const tz = selectedSite?.timezone ?? "America/New_York";

  // Los inicios se piden con la duración mínima del sitio; los fines válidos salen de /slots/ends.
  const slotsQuery = useAvailableSlots(siteId, day, minDuration, Boolean(siteId && day));
  const endsQuery = useAvailableEnds(siteId, day, startAt);
  const createRequest = useCreateRequest();

  const slots = useMemo(() => slotsQuery.data ?? [], [slotsQuery.data]);
  const ends = useMemo(() => endsQuery.data ?? [], [endsQuery.data]);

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
  }, [siteId, day]);

  // Prellenado desde la grilla: ?start=HH:mm se resuelve contra los inicios disponibles.
  useEffect(() => {
    if (!pendingStart || !slotsQuery.isSuccess) return;
    const match = slots.find((slot) => siteClockTime(slot.start_at, tz) === pendingStart);
    if (match) setStartAt(match.start_at);
    setPendingStart(null);
  }, [pendingStart, slots, slotsQuery.isSuccess, tz]);

  useEffect(() => {
    if (!startAt) {
      setEndAt(null);
      return;
    }
    if (ends.length === 0) return;
    setEndAt((current) => (current && ends.includes(current) ? current : ends[0]));
  }, [startAt, ends]);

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
    const references = refs
      .map((row) => ({ type: row.type, value: row.value.trim() }))
      .filter((row) => row.value.length > 0);
    const quantity = Number(receiving.quantity);
    if (!siteId) errors.site = t("yms.form.required");
    if (!isClient && !clientId) errors.client = t("yms.form.required");
    if (!day) errors.day = t("yms.form.required");
    if (!startAt) errors.start = t("yms.form.required");
    if (!endAt) errors.end = t("yms.form.required");
    if (references.length === 0) errors.references = t("yms.form.referenceRequired");
    if (!receiving.receivingType) errors.receiving = t("yms.form.required");
    if (receiving.receivingType === "normal") {
      if (!receiving.materialType) errors.material = t("yms.form.required");
      if (!/^\d+$/.test(receiving.quantity.trim()) || quantity <= 0) {
        errors.quantity = t("yms.form.quantityInvalid");
      }
    }
    setFieldErrors(errors);
    if (Object.keys(errors).length) return;

    // La API recibe start_at + duration_minutes; la duración es (fin - inicio) en minutos.
    const durationMinutes = Math.round(
      (new Date(endAt!).getTime() - new Date(startAt!).getTime()) / 60_000,
    );
    const isNormal = receiving.receivingType === "normal";
    const body: CreateAppointmentBody = {
      site_id: siteId!,
      // Un cliente nunca envía client_id: el backend usa su alcance.
      client_id: isClient ? undefined : clientId,
      start_at: startAt!,
      duration_minutes: durationMinutes,
      references,
      notify_emails: emails,
      notes: notes.trim() || null,
      carrier: carrier.trim() || null,
      vehicle_type: vehicleType.trim() || null,
      container_or_trailer: container.trim() || null,
      plate: plate.trim() || null,
      driver_name: driverName.trim() || null,
      driver_phone: driverPhone.trim() || null,
      receiving_type: receiving.receivingType as "normal" | "return",
      material_type: isNormal ? (receiving.materialType as "pallets" | "cartons") : null,
      expected_pallets: isNormal && receiving.materialType === "pallets" ? quantity : null,
      expected_cartons: isNormal && receiving.materialType === "cartons" ? quantity : null,
    };

    try {
      const created = await createRequest.mutateAsync(body);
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

  if (!canRequest) {
    return (
      <div data-theme="cabina" className="-m-3 min-h-full bg-cabina-bg p-4 font-plex sm:-m-5 sm:p-5">
        <EmptyState title={t("yms.form.noPermissionTitle")} detail={t("yms.form.noPermission")} />
      </div>
    );
  }

  const busy = createRequest.isPending;
  const durationLabel =
    startAt && endAt
      ? `${Math.round((new Date(endAt).getTime() - new Date(startAt).getTime()) / 60_000)} min`
      : "—";
  const selectClass = `h-8 w-full rounded-lg border border-cabina-b2 bg-cabina-s1 px-3 text-[13px] ${cabinaFocus}`;
  const clientLabel = meQuery.data?.name ?? meQuery.data?.shortname ?? "—";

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

      {isClient ? (
        <p className="mb-4 rounded-lg border border-cabina-b1 bg-cabina-s1 px-3 py-2 text-[13px] text-cabina-t2">
          {t("yms.form.clientLead")}
        </p>
      ) : null}

      <YmsCatalogGate sites={sitesQuery} clients={isClient ? undefined : clientsQuery}>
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
                  className={selectClass}
                >
                  {sites.map((site) => (
                    <option key={site.id} value={site.id}>
                      {site.name}
                    </option>
                  ))}
                </select>
              )}
            </Field>

            {isClient ? (
              <Field id="yms-client" label={t("yms.form.client")}>
                <TextField id="yms-client" value={clientLabel} readOnly aria-label={t("yms.form.clientReadonly")} />
              </Field>
            ) : (
              <Field id="yms-client" label={t("yms.form.client")} required error={fieldErrors.client}>
                <select
                  id="yms-client"
                  value={clientId ?? ""}
                  onChange={(event) => setClientId(Number(event.target.value))}
                  className={selectClass}
                >
                  <option value="">—</option>
                  {(clientsQuery.data ?? []).map((client) => (
                    <option key={client.id} value={client.id}>
                      {client.name}
                    </option>
                  ))}
                </select>
              </Field>
            )}

            <div className="grid gap-3 sm:grid-cols-3">
              <Field id="yms-day" label={t("yms.form.date")} required error={fieldErrors.day}>
                <TextField
                  id="yms-day"
                  type="date"
                  value={day ?? ""}
                  onChange={(event) => setDay(event.target.value)}
                  error={Boolean(fieldErrors.day)}
                />
              </Field>
              <DockTimeStepper
                id="yms-start"
                label={t("yms.form.startTime")}
                slots={slots}
                loading={slotsQuery.isPending && Boolean(siteId && day)}
                value={startAt}
                timeZone={tz}
                locale={locale}
                emptyLabel={t("yms.form.noSlots")}
                error={fieldErrors.start}
                onChange={setStartAt}
              />
              <Field id="yms-end" label={t("yms.form.endTime")} required error={fieldErrors.end}>
                {startAt && ends.length === 0 && endsQuery.isSuccess ? (
                  <p className="rounded-lg border border-cabina-b2 bg-cabina-s2 px-3 py-2 text-[13px] text-cabina-t2">
                    {t("yms.form.noEnds")}
                  </p>
                ) : (
                  <select
                    id="yms-end"
                    value={endAt ?? ""}
                    disabled={!startAt || ends.length === 0}
                    onChange={(event) => setEndAt(event.target.value)}
                    className={selectClass}
                  >
                    <option value="" disabled>
                      —
                    </option>
                    {ends.map((end) => (
                      <option key={end} value={end}>
                        {formatSiteTime(end, tz, locale)}
                      </option>
                    ))}
                  </select>
                )}
              </Field>
            </div>

            <ReceivingFields value={receiving} errors={fieldErrors} onChange={setReceiving} />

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
                            i === index ? { ...item, type: event.target.value as RefRow["type"] } : item,
                          ),
                        )
                      }
                      className={`h-8 rounded-lg border border-cabina-b2 bg-cabina-s1 px-2 text-[13px] ${cabinaFocus}`}
                    >
                      {REF_TYPES.map((type) => (
                        <option key={type} value={type}>
                          {REF_LABELS[type]}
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
              {fieldErrors.references ? (
                <p className="mt-1 text-[13px] text-cabina-neg">{fieldErrors.references}</p>
              ) : null}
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
                <dd className="font-medium text-cabina-t1">{durationLabel}</dd>
              </div>
            </dl>
            {formError ? (
              <p className="rounded-lg border border-cabina-neg/30 bg-[var(--wash-hot)] px-3 py-2 text-[13px] text-cabina-neg" role="alert">
                {formError}
              </p>
            ) : null}
            <Button type="submit" variant="primary" className="w-full" busy={busy} size="lg">
              {t("yms.form.submitRequest")}
            </Button>
          </aside>
        </form>
      </YmsCatalogGate>
    </div>
  );
}

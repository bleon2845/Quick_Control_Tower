"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { Check, CheckCircle2, Copy, Info } from "lucide-react";
import { CargoStep } from "@/features/yms/components/request/CargoStep";
import { NotificationsStep } from "@/features/yms/components/request/NotificationsStep";
import { RequestCheckpoints } from "@/features/yms/components/request/RequestCheckpoints";
import { ReviewStep } from "@/features/yms/components/request/ReviewStep";
import { ScheduleStep } from "@/features/yms/components/request/ScheduleStep";
import { TransportStep } from "@/features/yms/components/request/TransportStep";
import { YmsCatalogGate } from "@/features/yms/components/YmsCatalogGate";
import {
  useAvailableEnds,
  useAvailableSlots,
  useClients,
  useCreateRequest,
  useSites,
  useYmsMe,
} from "@/features/yms/hooks/useYms";
import {
  fillTemplate,
  formatSiteDateTimeRange,
  formatSiteTime,
  siteCalendarDay,
  siteClockTime,
  todayInSiteZone,
} from "@/features/yms/model/format";
import {
  REQUEST_FORM_STEPS,
  addEmailUnique,
  buildCreateAppointmentBody,
  canNavigateToStep,
  cargoSummaryValue,
  commitDraftEmail,
  commitDraftReference,
  isEmail,
  isStepFieldsComplete,
  nextStepKey,
  notificationsSummaryValue,
  prevStepKey,
  scheduleSummaryValue,
  transportSummaryValue,
  validateStep,
  type RequestFormDraft,
  type RequestStepKey,
  type WizardView,
} from "@/features/yms/model/request-form";
import { YmsApiError, type AppointmentCreated } from "@/features/yms/model/types";
import { useAuth } from "@/context/AuthContext";
import { useTranslation } from "@/i18n/LanguageProvider";
import { Button } from "@/shared/ui/button";
import { Modal } from "@/shared/ui/modal";
import { PageHeader } from "@/shared/ui/page-header";
import { EmptyState } from "@/shared/ui/state-message";

const DEFAULT_MIN_APPOINTMENT = 30;

function emptyDraft(seed: {
  siteId: number | null;
  day: string | null;
}): RequestFormDraft {
  return {
    direction: "inbound",
    siteId: seed.siteId,
    clientId: null,
    day: seed.day,
    startAt: null,
    endAt: null,
    refs: [],
    draftRef: { type: "", value: "" },
    receiving: { receivingType: "", materialType: "", quantity: "" },
    emails: [],
    carrier: "",
    vehicleType: "",
    container: "",
    plate: "",
    driverName: "",
    driverPhone: "",
    notes: "",
  };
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

  const [draft, setDraft] = useState<RequestFormDraft>(() =>
    emptyDraft({
      siteId: searchParams.get("site_id") ? Number(searchParams.get("site_id")) : null,
      day: searchParams.get("date"),
    }),
  );
  const [pendingStart, setPendingStart] = useState<string | null>(searchParams.get("start"));
  const [emailDraft, setEmailDraft] = useState("");
  const [view, setView] = useState<WizardView>("schedule");
  const [visited, setVisited] = useState<Set<RequestStepKey>>(() => new Set(["schedule"]));
  const [completed, setCompleted] = useState<Set<RequestStepKey>>(() => new Set());
  const [formError, setFormError] = useState<string | null>(null);
  const [fieldErrors, setFieldErrors] = useState<Record<string, string>>({});
  const [userEmailSeeded, setUserEmailSeeded] = useState(false);
  const [created, setCreated] = useState<AppointmentCreated | null>(null);
  const [copied, setCopied] = useState(false);
  const wizardRootRef = useRef<HTMLDivElement>(null);
  const stepTitleRef = useRef<HTMLHeadingElement>(null);
  const reviewTitleRef = useRef<HTMLHeadingElement>(null);
  const prevViewRef = useRef<WizardView>(view);
  const copiedTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);

  const selectedSite = sites.find((site) => site.id === draft.siteId) ?? null;
  const minDuration = selectedSite?.min_appointment_minutes ?? DEFAULT_MIN_APPOINTMENT;
  const tz = selectedSite?.timezone ?? "America/New_York";

  const slotsQuery = useAvailableSlots(
    draft.siteId,
    draft.day,
    minDuration,
    draft.direction,
    Boolean(draft.siteId && draft.day),
  );
  const endsQuery = useAvailableEnds(
    draft.siteId,
    draft.day,
    draft.startAt,
    draft.direction,
  );
  const createRequest = useCreateRequest();

  const slots = useMemo(() => slotsQuery.data ?? [], [slotsQuery.data]);
  const ends = useMemo(() => endsQuery.data ?? [], [endsQuery.data]);

  const validateCtx = useMemo(
    () => ({
      isClient: Boolean(isClient),
      requiredLabel: t("yms.form.required"),
      referenceRequiredLabel: t("yms.form.referenceRequired"),
      quantityInvalidLabel: t("yms.form.quantityInvalid"),
    }),
    [isClient, t],
  );

  const summaryLabels = useMemo(
    () => ({
      notStarted: t("yms.form.notStarted"),
      optionalSkipped: t("yms.form.optionalSkipped"),
      receivingNormal: t("yms.form.receivingNormal"),
      receivingReturn: t("yms.form.receivingReturn"),
      materialPallets: t("yms.form.materialPallets"),
      materialCartons: t("yms.form.materialCartons"),
      refsOne: t("yms.form.refsOne"),
      refsMany: t("yms.form.refsMany"),
    }),
    [t],
  );

  useEffect(() => {
    if (sites.length === 0) return;
    if (draft.siteId == null || !sites.some((site) => site.id === draft.siteId)) {
      setDraft((prev) => ({ ...prev, siteId: sites[0].id }));
    }
  }, [sites, draft.siteId]);

  useEffect(() => {
    if (!selectedSite) return;
    setDraft((prev) => {
      if (prev.day) return prev;
      return { ...prev, day: todayInSiteZone(selectedSite.timezone) };
    });
  }, [selectedSite]);

  useEffect(() => {
    setDraft((prev) => {
      if (prev.startAt == null && prev.endAt == null) return prev;
      return { ...prev, startAt: null, endAt: null };
    });
  }, [draft.siteId, draft.day, draft.direction]);

  useEffect(() => {
    if (!pendingStart || !slotsQuery.isSuccess) return;
    const match = slots.find((slot) => siteClockTime(slot.start_at, tz) === pendingStart);
    if (match) setDraft((prev) => ({ ...prev, startAt: match.start_at }));
    setPendingStart(null);
  }, [pendingStart, slots, slotsQuery.isSuccess, tz]);

  useEffect(() => {
    if (!draft.startAt) {
      setDraft((prev) => (prev.endAt == null ? prev : { ...prev, endAt: null }));
      return;
    }
    if (ends.length === 0) return;
    setDraft((prev) => {
      const current = prev.endAt;
      const next = current && ends.includes(current) ? current : ends[0];
      return next === current ? prev : { ...prev, endAt: next };
    });
  }, [draft.startAt, ends]);

  useEffect(() => {
    if (userEmailSeeded) return;
    const email = user?.email?.trim();
    if (!email || !isEmail(email)) return;
    setDraft((prev) => ({ ...prev, emails: addEmailUnique(prev.emails, email) }));
    setUserEmailSeeded(true);
  }, [user?.email, userEmailSeeded]);

  useEffect(() => {
    if (prevViewRef.current === view) return;
    prevViewRef.current = view;
    const root = wizardRootRef.current;
    if (root && root.getBoundingClientRect().top < 0) {
      root.scrollIntoView({ behavior: "smooth", block: "start" });
    }
    const title = view === "review" ? reviewTitleRef.current : stepTitleRef.current;
    title?.focus({ preventScroll: true });
  }, [view]);

  function patchDraft(patch: Partial<RequestFormDraft>) {
    setDraft((prev) => ({ ...prev, ...patch }));
  }

  function markVisited(key: RequestStepKey) {
    setVisited((prev) => {
      if (prev.has(key)) return prev;
      const next = new Set(prev);
      next.add(key);
      return next;
    });
  }

  function markCompleted(key: RequestStepKey) {
    setCompleted((prev) => {
      if (prev.has(key)) return prev;
      const next = new Set(prev);
      next.add(key);
      return next;
    });
  }

  function goTo(next: WizardView, errors: Record<string, string> = {}) {
    if (next !== "review") markVisited(next);
    setView(next);
    setFieldErrors(errors);
  }

  /** Sale de Notifications commitiendo el email en draft; si es inválido, se queda. */
  function navigateTo(next: WizardView) {
    if (view === "notifications" && next !== "notifications") {
      const committed = commitDraftEmail(draft.emails, emailDraft, t("yms.form.invalidEmail"));
      if (committed.error) {
        setFieldErrors((prev) => ({ ...prev, email: committed.error! }));
        return;
      }
      setDraft((prev) => ({ ...prev, emails: committed.emails }));
      setEmailDraft(committed.draft);
    }
    goTo(next);
  }

  function continueFrom(step: RequestStepKey) {
    setFormError(null);
    let working = draft;

    if (step === "cargo") {
      const committed = commitDraftReference(
        draft.refs,
        draft.draftRef,
        t("yms.form.referenceRequired"),
      );
      if (committed.error) {
        setFieldErrors({ references: committed.error });
        return;
      }
      working = { ...draft, refs: committed.refs, draftRef: committed.draft };
      setDraft(working);
    }

    if (step === "notifications") {
      const committed = commitDraftEmail(draft.emails, emailDraft, t("yms.form.invalidEmail"));
      if (committed.error) {
        setFieldErrors({ email: committed.error });
        return;
      }
      working = { ...working, emails: committed.emails };
      setDraft(working);
      setEmailDraft(committed.draft);
    }

    const errors = validateStep(step, working, validateCtx);
    setFieldErrors(errors);
    if (Object.keys(errors).length) return;

    markCompleted(step);
    const next = nextStepKey(step);
    goTo(next);
  }

  function backFrom(step: RequestStepKey) {
    const prev = prevStepKey(step);
    if (prev) navigateTo(prev);
  }

  function addReference() {
    const committed = commitDraftReference(draft.refs, draft.draftRef, t("yms.form.referenceRequired"));
    if (committed.error) {
      setFieldErrors((prev) => ({ ...prev, references: committed.error! }));
      return;
    }
    if (committed.refs === draft.refs && !draft.draftRef.type && !draft.draftRef.value.trim()) {
      setFieldErrors((prev) => ({ ...prev, references: t("yms.form.referenceRequired") }));
      return;
    }
    setDraft((prev) => ({ ...prev, refs: committed.refs, draftRef: committed.draft }));
    setFieldErrors((prev) => {
      const next = { ...prev };
      delete next.references;
      return next;
    });
  }

  function addEmail() {
    const committed = commitDraftEmail(draft.emails, emailDraft, t("yms.form.invalidEmail"));
    if (committed.error) {
      setFieldErrors((prev) => ({ ...prev, email: committed.error! }));
      return;
    }
    if (!emailDraft.trim()) return;
    setDraft((prev) => ({ ...prev, emails: committed.emails }));
    setEmailDraft(committed.draft);
    setFieldErrors((prev) => {
      const next = { ...prev };
      delete next.email;
      return next;
    });
  }

  async function submitAll() {
    setFormError(null);
    let working = draft;

    const emailCommit = commitDraftEmail(working.emails, emailDraft, t("yms.form.invalidEmail"));
    if (emailCommit.error) {
      goTo("notifications", { email: emailCommit.error });
      return;
    }
    working = { ...working, emails: emailCommit.emails };
    setEmailDraft(emailCommit.draft);

    const cargoCommit = commitDraftReference(working.refs, working.draftRef, t("yms.form.referenceRequired"));
    if (cargoCommit.error) {
      setDraft(working);
      goTo("cargo", { references: cargoCommit.error });
      return;
    }
    working = { ...working, refs: cargoCommit.refs, draftRef: cargoCommit.draft };
    setDraft(working);

    for (const step of REQUEST_FORM_STEPS) {
      const key = step.key as RequestStepKey;
      const errors = validateStep(key, working, validateCtx);
      if (Object.keys(errors).length) {
        goTo(key, errors);
        return;
      }
      markCompleted(key);
    }

    if (created) return;

    const body = buildCreateAppointmentBody(working, Boolean(isClient));
    try {
      const result = await createRequest.mutateAsync(body);
      setCreated(result);
      setCopied(false);
    } catch (error) {
      if (error instanceof YmsApiError) {
        setFormError(
          error.status === 409 && error.code === "no_dock_available"
            ? t("yms.form.noDockAvailable")
            : error.detail,
        );
        if (error.status === 409) {
          void slotsQuery.refetch();
          setDraft((prev) => ({ ...prev, startAt: null, endAt: null }));
          setCompleted((prev) => {
            const next = new Set(prev);
            next.delete("schedule");
            return next;
          });
          goTo("schedule");
        }
        return;
      }
      setFormError(t("yms.form.submitError"));
    }
  }

  function goToBoardFromSuccess() {
    if (!created) return;
    const day = siteCalendarDay(created.start_at, created.site_timezone);
    router.replace(`/platform/warehouse/yms?site_id=${created.site_id}&date=${day}`);
  }

  async function copyAppointmentNumber() {
    if (!created) return;
    try {
      await navigator.clipboard.writeText(created.number);
      setCopied(true);
      if (copiedTimerRef.current) clearTimeout(copiedTimerRef.current);
      copiedTimerRef.current = setTimeout(() => setCopied(false), 2000);
    } catch {
      // Portapapeles no disponible: sin mensaje de error.
    }
  }

  useEffect(() => {
    return () => {
      if (copiedTimerRef.current) clearTimeout(copiedTimerRef.current);
    };
  }, []);

  if (!canRequest) {
    return (
      <div data-theme="cabina" className="-m-3 min-h-full bg-cabina-bg p-4 font-plex text-cabina-t1 sm:-m-5 sm:p-5">
        <EmptyState title={t("yms.form.noPermissionTitle")} detail={t("yms.form.noPermission")} />
      </div>
    );
  }

  const busy = createRequest.isPending;
  const clientLabel = meQuery.data?.name ?? meQuery.data?.shortname ?? "—";
  const clients = clientsQuery.data ?? [];
  const activeStep = view === "review" ? null : view;
  const stepNumber = activeStep ? REQUEST_FORM_STEPS.findIndex((step) => step.key === activeStep) + 1 : 0;
  const nextLabel =
    activeStep && nextStepKey(activeStep) !== "review"
      ? t(`yms.form.steps.${nextStepKey(activeStep)}` as "yms.form.steps.cargo")
      : null;

  const dateLabel = draft.day
    ? new Intl.DateTimeFormat(locale, {
        weekday: "short",
        month: "short",
        day: "numeric",
        timeZone: "UTC",
      }).format(new Date(`${draft.day}T00:00:00Z`))
    : null;
  const startLabel = draft.startAt ? formatSiteTime(draft.startAt, tz, locale) : null;
  const endLabel = draft.endAt ? formatSiteTime(draft.endAt, tz, locale) : null;

  function stepIsComplete(key: RequestStepKey): boolean {
    if (key === "transport" || key === "notifications") return completed.has(key);
    return isStepFieldsComplete(key, draft, { isClient: Boolean(isClient) });
  }

  const derivedCompleted = new Set<RequestStepKey>(
    REQUEST_FORM_STEPS.map((step) => step.key as RequestStepKey).filter(stepIsComplete),
  );

  const checkpointItems = REQUEST_FORM_STEPS.map((step) => {
    const key = step.key as RequestStepKey;
    const isActive = view === key;
    const isComplete = stepIsComplete(key);
    const state = isActive ? ("active" as const) : isComplete ? ("complete" as const) : ("pending" as const);
    const value =
      key === "schedule"
        ? scheduleSummaryValue({
            siteName: selectedSite?.name ?? null,
            dateLabel,
            startLabel,
            endLabel,
            notStarted: summaryLabels.notStarted,
          })
        : key === "cargo"
          ? cargoSummaryValue(draft, summaryLabels)
          : key === "transport"
            ? transportSummaryValue(draft, completed.has("transport"), summaryLabels)
            : notificationsSummaryValue(draft, completed.has("notifications"), summaryLabels);
    return {
      key,
      label: t(`yms.form.steps.${key}` as "yms.form.steps.schedule"),
      value,
      state,
      clickable:
        isActive ||
        canNavigateToStep({
          target: key,
          active: view === "review" ? "schedule" : (view as RequestStepKey),
          visited,
          completed: derivedCompleted,
        }),
    };
  });

  const completeCount = derivedCompleted.size;
  const allComplete = completeCount === REQUEST_FORM_STEPS.length;

  const selectedClientName =
    isClient
      ? clientLabel
      : (clients.find((client) => client.id === draft.clientId)?.name ?? null);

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

      <YmsCatalogGate sites={sitesQuery} clients={isClient ? undefined : clientsQuery}>
        <div ref={wizardRootRef} className="space-y-4">
          <RequestCheckpoints
            items={checkpointItems}
            completeCount={completeCount}
            allComplete={allComplete}
            onSelect={(key) => navigateTo(key)}
            onReview={() => {
              if (!allComplete) return;
              navigateTo("review");
            }}
          />

          {view === "review" ? (
            <ReviewStep
              draft={draft}
              siteName={selectedSite?.name ?? "—"}
              clientName={selectedClientName}
              timeZone={tz}
              locale={locale}
              formError={formError}
              busy={busy}
              submitLocked={created != null}
              titleRef={reviewTitleRef}
              onEdit={(key) => navigateTo(key)}
              onSubmit={() => void submitAll()}
            />
          ) : (
            <section className="rounded-xl border border-cabina-b1 bg-cabina-s1 p-4 shadow-card sm:p-5">
              <p className="font-mono text-[11px] font-semibold uppercase tracking-[0.14em] text-cabina-t2">
                {fillTemplate(t("yms.form.stepOf"), {
                  x: stepNumber,
                  n: REQUEST_FORM_STEPS.length,
                })}
              </p>
              <h2
                ref={stepTitleRef}
                tabIndex={-1}
                className="mt-1 text-[20px] font-semibold outline-none text-cabina-t1"
              >
                {t(`yms.form.steps.${view}` as "yms.form.steps.schedule")}
              </h2>
              <p className="mt-1 text-[13px] text-cabina-t2">
                {t(`yms.form.steps.${view}Help` as "yms.form.steps.scheduleHelp")}
              </p>

              {formError && view === "schedule" ? (
                <p
                  className="mt-4 rounded-lg border border-cabina-neg bg-[var(--wash-hot)] px-3 py-2 text-[13px] text-cabina-neg"
                  role="alert"
                >
                  {formError}
                </p>
              ) : null}

              <div className="mt-5">
                {view === "schedule" ? (
                  <ScheduleStep
                    sites={sites}
                    clients={clients}
                    isClient={Boolean(isClient)}
                    clientLabel={clientLabel}
                    direction={draft.direction}
                    siteId={draft.siteId}
                    clientId={draft.clientId}
                    day={draft.day}
                    startAt={draft.startAt}
                    endAt={draft.endAt}
                    timeZone={tz}
                    locale={locale}
                    slots={slots}
                    ends={ends}
                    slotsPending={Boolean(draft.siteId && draft.day) && slotsQuery.isPending}
                    slotsError={Boolean(draft.siteId && draft.day) && slotsQuery.isError}
                    endsPending={Boolean(draft.startAt) && endsQuery.isPending}
                    endsError={Boolean(draft.startAt) && endsQuery.isError}
                    errors={fieldErrors}
                    onDirection={(direction) => patchDraft({ direction })}
                    onSiteId={(siteId) => patchDraft({ siteId })}
                    onClientId={(clientId) => patchDraft({ clientId })}
                    onDay={(day) => patchDraft({ day })}
                    onStartAt={(startAt) => patchDraft({ startAt })}
                    onEndAt={(endAt) => patchDraft({ endAt })}
                    onRetrySlots={() => void slotsQuery.refetch()}
                    onRetryEnds={() => void endsQuery.refetch()}
                  />
                ) : null}
                {view === "cargo" ? (
                  <CargoStep
                    receiving={draft.receiving}
                    refs={draft.refs}
                    draftRef={draft.draftRef}
                    errors={fieldErrors}
                    onReceiving={(receiving) => patchDraft({ receiving })}
                    onDraftRef={(draftRef) => patchDraft({ draftRef })}
                    onAddRef={addReference}
                    onRemoveRef={(index) =>
                      setDraft((prev) => ({
                        ...prev,
                        refs: prev.refs.filter((_, i) => i !== index),
                      }))
                    }
                  />
                ) : null}
                {view === "transport" ? (
                  <TransportStep
                    carrier={draft.carrier}
                    vehicleType={draft.vehicleType}
                    container={draft.container}
                    plate={draft.plate}
                    driverName={draft.driverName}
                    driverPhone={draft.driverPhone}
                    onCarrier={(carrier) => patchDraft({ carrier })}
                    onVehicleType={(vehicleType) => patchDraft({ vehicleType })}
                    onContainer={(container) => patchDraft({ container })}
                    onPlate={(plate) => patchDraft({ plate })}
                    onDriverName={(driverName) => patchDraft({ driverName })}
                    onDriverPhone={(driverPhone) => patchDraft({ driverPhone })}
                  />
                ) : null}
                {view === "notifications" ? (
                  <NotificationsStep
                    emails={draft.emails}
                    emailDraft={emailDraft}
                    userEmail={user?.email ?? null}
                    notes={draft.notes}
                    emailError={fieldErrors.email}
                    onEmailDraft={setEmailDraft}
                    onAddEmail={addEmail}
                    onRemoveEmail={(email) =>
                      setDraft((prev) => ({
                        ...prev,
                        emails: prev.emails.filter((item) => item !== email),
                      }))
                    }
                    onNotes={(notes) => patchDraft({ notes })}
                  />
                ) : null}
              </div>

              <div className="mt-6 flex flex-wrap items-center justify-between gap-2 border-t border-cabina-b1 pt-4">
                {prevStepKey(view) ? (
                  <Button type="button" variant="secondary" onClick={() => backFrom(view)}>
                    {t("yms.form.wizardBack")}
                  </Button>
                ) : (
                  <span />
                )}
                <Button type="button" variant="primary" onClick={() => continueFrom(view)}>
                  {nextLabel
                    ? fillTemplate(t("yms.form.continueTo"), { step: nextLabel })
                    : t("yms.form.reviewRequest")}
                </Button>
              </div>
            </section>
          )}
        </div>
      </YmsCatalogGate>

      <Modal
        open={created != null}
        title={t("yms.form.successTitle")}
        closeLabel={t("yms.detail.close")}
        onClose={goToBoardFromSuccess}
        panelClassName="max-w-md"
      >
        {created ? (
          <div className="space-y-4">
            <div className="flex items-start gap-3">
              <CheckCircle2 className="mt-0.5 h-7 w-7 shrink-0 text-cabina-pos" aria-hidden />
              <p className="text-[14px] text-cabina-t1">{t("yms.form.successLead")}</p>
            </div>

            <div className="flex items-end justify-between gap-3 rounded-lg bg-cabina-y p-4 text-cabina-on-y">
              <div className="min-w-0">
                <p className="text-[11px] font-semibold uppercase tracking-[0.08em]">
                  {t("yms.form.successNumber")}
                </p>
                <p className="mt-1 truncate font-mono text-[28px] font-bold tabular-nums leading-none">
                  {created.number}
                </p>
              </div>
              <Button
                type="button"
                variant="secondary"
                className="shrink-0"
                icon={copied ? <Check className="h-3.5 w-3.5" aria-hidden /> : <Copy className="h-3.5 w-3.5" aria-hidden />}
                onClick={() => void copyAppointmentNumber()}
              >
                {copied ? t("yms.form.copied") : t("yms.form.copy")}
              </Button>
            </div>

            <dl className="space-y-2 text-[13px]">
              <div className="flex justify-between gap-3">
                <dt className="text-cabina-t3">{t("yms.form.site")}</dt>
                <dd className="font-medium text-cabina-t1 text-right">
                  {selectedSite?.name ?? String(created.site_id)}
                </dd>
              </div>
              <div className="flex justify-between gap-3">
                <dt className="text-cabina-t3">{t("yms.form.successDateTime")}</dt>
                <dd className="font-medium text-cabina-t1 text-right">
                  {formatSiteDateTimeRange(
                    created.start_at,
                    created.end_at,
                    created.site_timezone,
                    locale,
                  )}
                </dd>
              </div>
              <div className="flex justify-between gap-3">
                <dt className="text-cabina-t3">{t("yms.form.operationType")}</dt>
                <dd className="text-right font-medium text-cabina-t1">
                  {t(`yms.direction.${draft.direction}`)}
                </dd>
              </div>
              <div className="flex justify-between gap-3">
                <dt className="text-cabina-t3">{t("yms.form.successStatus")}</dt>
                <dd className="font-medium text-cabina-t1 text-right">
                  {t("yms.status.requested")}
                </dd>
              </div>
            </dl>

            <div className="flex gap-2 rounded-lg border border-cabina-b1 bg-cabina-s2 p-3">
              <Info className="mt-0.5 h-4 w-4 shrink-0 text-cabina-info" aria-hidden />
              <div className="space-y-1 text-[12.5px] text-cabina-t2">
                <p>{t("yms.form.successGateHint")}</p>
                <p>{t("yms.form.successReviewHint")}</p>
              </div>
            </div>

            <Button
              type="button"
              variant="primary"
              size="lg"
              className="w-full"
              data-autofocus
              onClick={goToBoardFromSuccess}
            >
              {t("yms.form.successGoBoard")}
            </Button>
          </div>
        ) : null}
      </Modal>
    </div>
  );
}

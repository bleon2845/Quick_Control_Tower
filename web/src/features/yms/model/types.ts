export type ReceivingType = "normal" | "return";
export type MaterialType = "pallets" | "cartons";
export type AppointmentDirection = "inbound" | "outbound";

export type YmsMe = {
  is_client: boolean;
  client_id?: number;
  shortname?: string;
  name?: string;
  enabled_actions: string[];
};

export type YmsReference = {
  type: string;
  value: string;
};

export type BoardAppointment = {
  number: string;
  status: string;
  start_at: string;
  end_at: string;
  suggested_dock_id: number | null;
  dock_id: number | null;
  client_id: number;
  client_shortname: string;
  client_name: string;
  references: YmsReference[];
  reschedule_count: number;
  arrived_late: boolean;
  arrived_at: string | null;
  docked_at: string | null;
  completed_at: string | null;
  direction: string;
  source: string;
  receiving_type?: ReceivingType | null;
  material_type?: MaterialType | null;
  expected_pallets?: number | null;
  expected_cartons?: number | null;
  plate?: string | null;
  vehicle_type?: string | null;
};

export type DockBoardDock = {
  id: number;
  code: string;
  name: string;
  direction: string;
  is_active: boolean;
  out_of_service_note: string | null;
  live_state: string;
  current_number: string | null;
  next_number: string | null;
  minutes_in_operation: number | null;
  appointments: BoardAppointment[];
  /** Cita at_dock viva, aunque sea de otro día. */
  current_appointment?: BoardAppointment | null;
  kind: "dock" | "ramp" | string;
};

export type BoardKpis = {
  appointments_today: number;
  pending_requests: number;
  at_dock_now: number;
  completed_today: number;
  late_count: number;
  over_time_count: number;
};

export type DockBoard = {
  site_id: number;
  site_timezone: string;
  site_late_tolerance_minutes: number;
  site_no_show_after_minutes: number;
  date: string;
  is_today: boolean;
  window_start_utc: string | null;
  window_end_utc: string | null;
  docks: DockBoardDock[];
  request_lane: BoardAppointment[];
  appointments: BoardAppointment[];
  kpis: BoardKpis;
  closure_reason: string | null;
};

export type YmsSite = {
  id: number;
  code: string;
  name: string;
  timezone: string;
  mode: string;
  late_tolerance_minutes: number;
  no_show_after_minutes: number;
  /** Duración mínima de cita en minutos (por defecto 30). */
  min_appointment_minutes?: number;
  /** Paso de duración en minutos (por defecto 30). */
  duration_step_minutes?: number;
  is_active: boolean;
};

export type YmsDock = {
  id: number;
  site_id: number;
  code: string;
  name: string;
  direction: string;
  is_active: boolean;
  out_of_service_note: string | null;
  sort_order: number;
  kind: "dock" | "ramp" | string;
};

export type YmsClient = {
  id: number;
  shortname: string;
  name: string;
  mintsoft_client_id: number | null;
  is_active: boolean;
};

export type AvailableSlot = {
  start_at: string;
  duration_minutes: number;
  dock_ids: number[];
};

export type DockOptionPurpose = "schedule" | "dock_in";

export type DockNextReserved = {
  number: string;
  start_at: string;
};

export type DockOption = {
  dock_id: number;
  code: string;
  kind: string;
  direction: string;
  is_active: boolean;
  out_of_service_note: string | null;
  can_serve: boolean;
  available: boolean;
  busy_with: string | null;
  /** Próxima reserva informativa (p. ej. en dock_in); puede faltar en respuestas antiguas. */
  next_reserved?: DockNextReserved | null;
};

export type ReasonCode = {
  action: string;
  code: string;
  label_en: string;
  label_es: string;
  sort_order: number;
};

export type StateDuration = {
  status: string;
  entered_at: string;
  left_at: string | null;
  minutes: number | null;
};

export type StatusHistoryItem = {
  from_status: string | null;
  to_status: string;
  action: string;
  reason_code: string | null;
  comment: string | null;
  occurred_at: string;
  actor_kind: string;
  actor_ref: string | null;
  is_revert: boolean;
};

export type ScheduleHistoryItem = {
  previous_start: string;
  previous_end: string;
  new_start: string;
  new_end: string;
  previous_suggested_dock_id: number | null;
  reason_code: string | null;
  comment: string | null;
  occurred_at: string;
  actor_kind: string;
  actor_ref: string | null;
};

export type AppointmentDetail = {
  number: string;
  status: string;
  site_id: number;
  client_id: number;
  client_shortname: string;
  client_name: string;
  direction: string;
  start_at: string;
  end_at: string;
  suggested_dock_id: number | null;
  dock_id: number | null;
  references: YmsReference[];
  notify_emails: string[];
  notes: string | null;
  carrier: string | null;
  vehicle_type: string | null;
  container_or_trailer: string | null;
  plate: string | null;
  driver_name: string | null;
  driver_phone: string | null;
  expected_pallets: number | null;
  expected_cartons: number | null;
  receiving_type?: ReceivingType | null;
  material_type?: MaterialType | null;
  source: string;
  source_ref: string | null;
  arrived_late: boolean;
  arrived_at: string | null;
  docked_at: string | null;
  completed_at: string | null;
  captured_plate: string | null;
  plate_confidence: number | null;
  reschedule_count: number;
  version: number;
  status_history: StatusHistoryItem[];
  schedule_history: ScheduleHistoryItem[];
  state_durations: StateDuration[];
  allowed_actions: string[];
  site_timezone: string;
  site_late_tolerance_minutes?: number;
  site_no_show_after_minutes?: number;
  /** Estado destino del revert, o null si no hay revert disponible. */
  revert_to?: string | null;
};

export type CreateAppointmentBody = {
  site_id: number;
  client_id?: number | null;
  direction: AppointmentDirection;
  start_at: string;
  duration_minutes: number;
  references: YmsReference[];
  notify_emails: string[];
  notes?: string | null;
  carrier?: string | null;
  vehicle_type?: string | null;
  container_or_trailer?: string | null;
  plate?: string | null;
  driver_name?: string | null;
  driver_phone?: string | null;
  expected_pallets?: number | null;
  expected_cartons?: number | null;
  receiving_type: ReceivingType;
  material_type?: MaterialType | null;
};

export type UpdateDriverBody = {
  driver_name: string | null;
  driver_phone: string | null;
  plate: string | null;
  version: number;
};

export type ApproveAppointmentBody = {
  version: number;
  suggested_dock_id: number;
  comment?: string | null;
};

export type ReasonAppointmentBody = {
  version: number;
  reason_code: string;
  comment?: string | null;
};

export type RescheduleAppointmentBody = ReasonAppointmentBody & {
  start_at: string;
  duration_minutes: number;
  suggested_dock_id?: number | null;
};

export type ModifyAppointmentBody = {
  version: number;
  references?: YmsReference[];
  notify_emails?: string[];
  notes?: string | null;
  carrier?: string | null;
  vehicle_type?: string | null;
  container_or_trailer?: string | null;
  plate?: string | null;
  driver_name?: string | null;
  driver_phone?: string | null;
  quantity?: number | null;
};

export type CheckInAppointmentBody = {
  version: number;
  observed_plate?: string | null;
  comment?: string | null;
};

export type DockInAppointmentBody = {
  version: number;
  dock_id: number;
  comment?: string | null;
};

export type CompleteAppointmentBody = {
  version: number;
  comment?: string | null;
};

export type DockOptionsParams = {
  startAt?: string;
  durationMinutes?: number;
  purpose?: DockOptionPurpose;
  signal?: AbortSignal;
};

export type UpdateTolerancesBody = {
  late_tolerance_minutes: number;
  no_show_after_minutes: number;
  min_appointment_minutes: number;
  duration_step_minutes: number;
  expected_updated_at: string;
};

export type AppointmentCreated = {
  number: string;
  status: string;
  start_at: string;
  end_at: string;
  site_id: number;
  client_id: number;
  suggested_dock_id: number | null;
  version: number;
  site_timezone: string;
};

export class YmsApiError extends Error {
  readonly status: number;
  readonly code: string | null;
  readonly detail: string;
  readonly numbers: string[];

  constructor(
    status: number,
    detail: string,
    code: string | null = null,
    numbers: string[] = [],
  ) {
    super(detail);
    this.name = "YmsApiError";
    this.status = status;
    this.code = code;
    this.detail = detail;
    this.numbers = numbers;
  }
}

export type SiteSettings = {
  site_id: number;
  site_code: string;
  site_name: string;
  site_timezone: string;
  late_tolerance_minutes: number;
  no_show_after_minutes: number;
  min_appointment_minutes?: number;
  duration_step_minutes?: number;
  updated_at: string;
  windows: { weekday: number; opens_at: string; closes_at: string }[];
  closures: {
    id: number;
    closed_on: string;
    reason: string;
    source: string;
    created_at: string | null;
    created_by: string | null;
  }[];
  docks: YmsDock[];
  last_changes: Record<
    string,
    { section: string; occurred_at: string; actor_ref: string } | null
  >;
};

export type UsHolidayPreview = {
  observed_on: string;
  name: string;
  already_exists: boolean;
  is_past: boolean;
};

export type SettingsSaved = {
  updated_at: string;
  inserted?: number | null;
};

-- Propósito: columnas promovidas por defecto de bigin_activity,
--   iguales a services/api/bigin_activities.py::_DEFAULT_PROMOTED_API_COLUMNS
--   vía ensure_promoted_activity_columns (todas TEXT NULL).
-- Riesgo: bajo. Solo ADD COLUMN IF NOT EXISTS. No borra columnas.
--   Columnas extra por BIGIN_ACTIVITY_PROMOTED_COLUMNS siguen siendo solo runtime.
-- Reversa: DROP COLUMN de cada una (opcional; puede haber datos).

-- Si la tabla no existe (la crea el ETL de Bigin), la migración no hace nada.
DO $$
BEGIN
    IF to_regclass('public.bigin_activity') IS NULL THEN
        RETURN;
    END IF;

    ALTER TABLE public.bigin_activity ADD COLUMN IF NOT EXISTS tag text;
    ALTER TABLE public.bigin_activity ADD COLUMN IF NOT EXISTS venue text;
    ALTER TABLE public.bigin_activity ADD COLUMN IF NOT EXISTS who_id text;
    ALTER TABLE public.bigin_activity ADD COLUMN IF NOT EXISTS what_id text;
    ALTER TABLE public.bigin_activity ADD COLUMN IF NOT EXISTS due_date text;
    ALTER TABLE public.bigin_activity ADD COLUMN IF NOT EXISTS reminder text;
    ALTER TABLE public.bigin_activity ADD COLUMN IF NOT EXISTS whatsapp text;
    ALTER TABLE public.bigin_activity ADD COLUMN IF NOT EXISTS call_type text;
    ALTER TABLE public.bigin_activity ADD COLUMN IF NOT EXISTS caller_id text;
    ALTER TABLE public.bigin_activity ADD COLUMN IF NOT EXISTS remind_at text;
    ALTER TABLE public.bigin_activity ADD COLUMN IF NOT EXISTS se_module text;
    ALTER TABLE public.bigin_activity ADD COLUMN IF NOT EXISTS created_by text;
    ALTER TABLE public.bigin_activity ADD COLUMN IF NOT EXISTS related_to text;
    ALTER TABLE public.bigin_activity ADD COLUMN IF NOT EXISTS call_agenda text;
    ALTER TABLE public.bigin_activity ADD COLUMN IF NOT EXISTS call_status text;
    ALTER TABLE public.bigin_activity ADD COLUMN IF NOT EXISTS closed_time text;
    ALTER TABLE public.bigin_activity ADD COLUMN IF NOT EXISTS event_title text;
    ALTER TABLE public.bigin_activity ADD COLUMN IF NOT EXISTS modified_by text;
    ALTER TABLE public.bigin_activity ADD COLUMN IF NOT EXISTS end_datetime text;
    ALTER TABLE public.bigin_activity ADD COLUMN IF NOT EXISTS participants text;
    ALTER TABLE public.bigin_activity ADD COLUMN IF NOT EXISTS call_duration text;
    ALTER TABLE public.bigin_activity ADD COLUMN IF NOT EXISTS check_in_time text;
    ALTER TABLE public.bigin_activity ADD COLUMN IF NOT EXISTS dialled_number text;
    ALTER TABLE public.bigin_activity ADD COLUMN IF NOT EXISTS start_datetime text;
    ALTER TABLE public.bigin_activity ADD COLUMN IF NOT EXISTS related_module text;
    ALTER TABLE public.bigin_activity ADD COLUMN IF NOT EXISTS mensaje_linkedin text;
    ALTER TABLE public.bigin_activity ADD COLUMN IF NOT EXISTS last_activity_time text;
    ALTER TABLE public.bigin_activity ADD COLUMN IF NOT EXISTS recurring_activity text;
    ALTER TABLE public.bigin_activity ADD COLUMN IF NOT EXISTS voice_recording__s text;
    ALTER TABLE public.bigin_activity ADD COLUMN IF NOT EXISTS call_duration_in_seconds text;
    ALTER TABLE public.bigin_activity ADD COLUMN IF NOT EXISTS all_day text;
END
$$;

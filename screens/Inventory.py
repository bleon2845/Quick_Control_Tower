"""Pistoleo secuencial: ubicación → SKU desde un único archivo de inventario."""

from __future__ import annotations

import base64
import io
import math
import struct
import wave
from hashlib import md5

import pandas as pd
import streamlit as st
import streamlit.components.v1 as components
import utils.ui as ui
from utils.auth import require_company_user, require_login
from services.inventory_lookup import (
    CASES_COLUMN,
    LOCATION_COLUMN,
    PALLET_QTY_COLUMN,
    SKU_COLUMN,
    UNITS_COLUMN,
    build_scan_catalog_from_inventory,
    export_scanned_rows_to_documents,
    load_inventory_file,
    lookup_inventory_row_by_location_sku,
    normalize_scan_value,
    prepare_inventory_dataframe,
    validate_scanned_location,
    validate_scanned_sku,
)

AUTO_EXPORT_THRESHOLD = 20

SCAN_STEP_LOCATION = "location"
SCAN_STEP_SKU = "sku"
INVENTORY_MODE_OFFLINE = "Offline (archivo local)"
INVENTORY_MODE_ONLINE = "Online (PostgreSQL)"

REGISTERED_TABLE_COLUMNS: tuple[tuple[str, str], ...] = (
    ("LOCATION", "Location"),
    ("SKU", "SKU"),
    ("CASES", "Cases"),
    ("UNITS", "Units"),
    ("PALLET_QTY", "Pallet QTY"),
)

st.set_page_config(
    page_title="Inventory | Quick Control Tower",
    page_icon="📦",
    layout="wide",
    initial_sidebar_state="expanded",
)

require_login()
require_company_user()
ui.apply_global_styles()

st.markdown(
    """
    <style>
    div[data-testid="stAudio"] { display: none !important; height: 0 !important; }
    .inventory-scan-spacer { height: 1.35rem; }
    .inventory-cards-spacer { height: 0.5rem; }
    </style>
    """,
    unsafe_allow_html=True,
)

ui.page_header(
    title="Inventory",
    subtitle="Un archivo con LOCATION, SKU, CASES, UNITS y PALLET QTY — pistoleo ubicación → SKU",
)

INVENTORY_FILE_HELP = (
    "Columnas requeridas: **LOCATION**, **SKU**, **CASES**, **UNITS**, **PALLET QTY**. "
    "Las ubicaciones y SKU válidos se toman de este mismo archivo."
)


def _init_session_state() -> None:
    defaults: dict[str, object] = {
        "inventory_mode": INVENTORY_MODE_OFFLINE,
        "inventory_df": None,
        "inventory_file_name": "",
        "inventory_source": "file",
        "inventory_active_upload_id": None,
        "inventory_db_bootstrapped": False,
        "inventory_scanned_rows": [],
        "inventory_export_path": None,
        "inventory_scan_location": "",
        "inventory_scan_sku": "",
        "inventory_scan_step": SCAN_STEP_LOCATION,
        "inventory_scanned_location": "",
        "inventory_scanned_sku": "",
        "inventory_alert_play": False,
        "inventory_alert_message": None,
        "inventory_alert_level": "error",
        "inventory_last_uploaded_hash": None,
        "inventory_sound_kind": "error",
        "inventory_scan_catalog": None,
    }
    for key, value in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = value


_init_session_state()


def _is_online_mode() -> bool:
    return st.session_state.get("inventory_mode") == INVENTORY_MODE_ONLINE


def _ensure_inventory_db_schema_once() -> None:
    if st.session_state.get("inventory_db_bootstrapped"):
        return
    from services import inventory_db

    inventory_db.ensure_online_inventory_schema()
    st.session_state["inventory_db_bootstrapped"] = True


def _try_load_latest_inventory_from_db() -> bool:
    """Carga el último snapshot desde PostgreSQL cuando no hay archivo en sesión."""
    from services import inventory_db

    latest = inventory_db.load_latest_inventory_snapshot()
    if not latest:
        return False

    df_latest, meta = latest
    if df_latest.empty:
        return False

    catalog = build_scan_catalog_from_inventory(df_latest)
    st.session_state["inventory_df"] = df_latest
    st.session_state["inventory_scan_catalog"] = catalog
    st.session_state["inventory_file_name"] = str(meta.get("source_filename") or "DB snapshot")
    st.session_state["inventory_source"] = "database"
    st.session_state["inventory_active_upload_id"] = meta.get("upload_id")
    st.session_state["inventory_last_uploaded_hash"] = meta.get("file_hash")
    return True


def _build_alert_tone_wav(*, freq: int = 880, duration_ms: int = 180, volume: float = 0.35) -> bytes:
    sample_rate = 44_100
    n_samples = int(sample_rate * (duration_ms / 1000.0))
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(sample_rate)
        for i in range(n_samples):
            amplitude = int(32767 * volume * math.sin(2 * math.pi * freq * i / sample_rate))
            wav.writeframes(struct.pack("<h", amplitude))
    return buffer.getvalue()


def _play_hidden_sound(wav_bytes: bytes) -> None:
    audio_b64 = base64.b64encode(wav_bytes).decode("ascii")
    components.html(
        f"""
        <audio autoplay style="display:none;height:0;width:0;">
            <source src="data:audio/wav;base64,{audio_b64}" type="audio/wav">
        </audio>
        """,
        height=0,
        width=0,
    )


def _trigger_alert(message: str, *, level: str = "error") -> None:
    st.session_state["inventory_alert_message"] = message
    st.session_state["inventory_alert_level"] = level
    st.session_state["inventory_alert_play"] = True
    st.session_state["inventory_sound_kind"] = "error"


def _trigger_success_sound() -> None:
    st.session_state["inventory_alert_play"] = True
    st.session_state["inventory_sound_kind"] = "success"


def _to_float(value: object) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return 0.0


def _display_value(value: object) -> str:
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return "—"
    text = str(value).strip()
    return text if text else "—"


def _reset_scan_sequence() -> None:
    st.session_state["inventory_scan_step"] = SCAN_STEP_LOCATION
    st.session_state["inventory_scanned_location"] = ""
    st.session_state["inventory_scanned_sku"] = ""
    st.session_state["inventory_scan_location"] = ""
    st.session_state["inventory_scan_sku"] = ""


def _scan_catalog() -> dict[str, set[str]]:
    catalog = st.session_state.get("inventory_scan_catalog")
    if isinstance(catalog, dict):
        return catalog
    return {"locations": set(), "skus": set()}


def _inventory_ready() -> bool:
    df = st.session_state.get("inventory_df")
    catalog = st.session_state.get("inventory_scan_catalog")
    return (
        df is not None
        and not df.empty
        and isinstance(catalog, dict)
        and bool(catalog.get("locations"))
        and bool(catalog.get("skus"))
    )


def _scan_prompt() -> str:
    catalog = _scan_catalog()
    step = st.session_state["inventory_scan_step"]
    if step == SCAN_STEP_LOCATION:
        n = len(catalog.get("locations", set()))
        return f"Pistolee una **ubicación** del archivo ({n:,} disponibles)"
    if step == SCAN_STEP_SKU:
        n = len(catalog.get("skus", set()))
        return f"Pistolee un **SKU** del archivo ({n:,} disponibles)"
    return "Al completar el SKU la captura se agrega a la tabla inferior"


def _build_registered_row(
    *,
    location: str,
    sku: str,
    cases: float,
    units: float,
    pallet_qty: float,
) -> dict:
    return {
        "LOCATION": location,
        "SKU": sku,
        "CASES": cases,
        "UNITS": units,
        "PALLET_QTY": pallet_qty,
    }


def _scanned_rows_dataframe(rows: list[dict]) -> pd.DataFrame:
    if not rows:
        return pd.DataFrame(columns=[label for _, label in REGISTERED_TABLE_COLUMNS])
    df = pd.DataFrame(rows)
    ordered = [key for key, _ in REGISTERED_TABLE_COLUMNS if key in df.columns]
    df = df[ordered]
    return df.rename(columns=dict(REGISTERED_TABLE_COLUMNS))


def _sync_captures_from_dataframe(edited_df: pd.DataFrame) -> None:
    rows: list[dict] = []
    for _, record in edited_df.iterrows():
        rows.append(
            {
                "LOCATION": record.get("Location", ""),
                "SKU": record.get("SKU", ""),
                "CASES": _to_float(record.get("Cases")),
                "UNITS": _to_float(record.get("Units")),
                "PALLET_QTY": _to_float(record.get("Pallet QTY")),
            }
        )
    st.session_state["inventory_scanned_rows"] = rows


def _register_capture_from_match(*, location: str, sku: str, source_row: dict) -> None:
    cases = _to_float(source_row.get(CASES_COLUMN))
    units = _to_float(source_row.get(UNITS_COLUMN))
    pallet_qty = _to_float(source_row.get(PALLET_QTY_COLUMN))
    registered = _build_registered_row(
        location=location,
        sku=sku,
        cases=cases,
        units=units,
        pallet_qty=pallet_qty,
    )
    st.session_state["inventory_scanned_rows"].append(registered)
    if _is_online_mode():
        try:
            from services import inventory_db

            _ensure_inventory_db_schema_once()
            inventory_db.insert_scan_validation(
                inventory_upload_id=st.session_state.get("inventory_active_upload_id"),
                location=location,
                sku=sku,
                cases=cases,
                units=units,
                pallet_qty=pallet_qty,
            )
        except Exception as exc:
            st.warning(f"No se pudo guardar la validación en PostgreSQL: {exc}")
    _trigger_success_sound()
    _reset_scan_sequence()


def _is_duplicate_registration(location: str, sku: str) -> bool:
    for item in st.session_state["inventory_scanned_rows"]:
        if (
            str(item.get("LOCATION", "")).strip() == location
            and str(item.get("SKU", "")).strip() == sku
        ):
            return True
    return False


def _on_location_scanned() -> None:
    if not _inventory_ready():
        return
    scanned = str(st.session_state.get("inventory_scan_location", "")).strip()
    if not scanned or st.session_state.get("inventory_scan_step") != SCAN_STEP_LOCATION:
        return

    catalog = _scan_catalog()
    ok, message = validate_scanned_location(scanned, catalog)
    if not ok:
        _trigger_alert(message or "Ubicación inválida.", level="error")
        st.session_state["inventory_scan_location"] = ""
        return

    value = normalize_scan_value(scanned) or scanned
    st.session_state["inventory_scanned_location"] = value
    st.session_state["inventory_scan_location"] = value
    st.session_state["inventory_scan_step"] = SCAN_STEP_SKU
    st.session_state["inventory_scan_sku"] = ""


def _on_sku_scanned() -> None:
    if not _inventory_ready():
        return
    df_inventory = st.session_state["inventory_df"]
    scanned = str(st.session_state.get("inventory_scan_sku", "")).strip()
    if not scanned or st.session_state.get("inventory_scan_step") != SCAN_STEP_SKU:
        return

    catalog = _scan_catalog()
    ok, message = validate_scanned_sku(scanned, catalog)
    if not ok:
        _trigger_alert(message or "SKU inválido.", level="error")
        st.session_state["inventory_scan_sku"] = ""
        return

    location = str(st.session_state.get("inventory_scanned_location", "")).strip()
    sku_value = normalize_scan_value(scanned) or scanned
    st.session_state["inventory_scanned_sku"] = sku_value
    st.session_state["inventory_scan_sku"] = sku_value

    match = lookup_inventory_row_by_location_sku(
        df_inventory,
        location=location,
        sku=sku_value,
    )
    if match is None:
        _trigger_alert(
            f"No hay fila para **{location}** y SKU **{sku_value}** en el archivo.",
            level="error",
        )
        st.session_state["inventory_scanned_sku"] = ""
        st.session_state["inventory_scan_sku"] = ""
        return

    if _is_duplicate_registration(location, sku_value):
        _trigger_alert(f"Registro repetido: {location} / {sku_value}.", level="warning")
        st.session_state["inventory_scan_sku"] = ""
        return

    _register_capture_from_match(location=location, sku=sku_value, source_row=match)


# --- Archivo de inventario -----------------------------------------------------
ui.section_title("ARCHIVO DE INVENTARIO")

mode_col, source_col = st.columns([2, 3])
with mode_col:
    selected_mode = st.radio(
        "Modo de trabajo",
        [INVENTORY_MODE_OFFLINE, INVENTORY_MODE_ONLINE],
        key="inventory_mode_selector",
        horizontal=False,
    )
if selected_mode != st.session_state.get("inventory_mode"):
    st.session_state["inventory_mode"] = selected_mode
    st.session_state["inventory_scanned_rows"] = []
    st.session_state["inventory_export_path"] = None
    _reset_scan_sequence()

with source_col:
    if _is_online_mode():
        st.caption("Modo Online: guarda snapshots y validaciones en PostgreSQL.")
        try:
            _ensure_inventory_db_schema_once()
        except Exception as exc:
            st.error(f"No se pudo preparar PostgreSQL para Inventory: {exc}")
    else:
        st.caption("Modo Offline: trabaja solo con el archivo cargado en esta sesión.")

st.caption(INVENTORY_FILE_HELP)

uploaded_file = st.file_uploader(
    "Inventario por ubicación (CSV o Excel)",
    type=["csv", "xlsx", "xls"],
    key="inventory_file_uploader",
)

if uploaded_file is not None:
    try:
        file_bytes = uploaded_file.getvalue()
        file_hash = md5(file_bytes).hexdigest()
        if st.session_state["inventory_last_uploaded_hash"] != file_hash:
            raw = load_inventory_file(file_bytes, uploaded_file.name)
            df = prepare_inventory_dataframe(raw)
            catalog = build_scan_catalog_from_inventory(df)
            st.session_state["inventory_df"] = df
            st.session_state["inventory_scan_catalog"] = catalog
            st.session_state["inventory_file_name"] = uploaded_file.name
            st.session_state["inventory_source"] = "file"
            st.session_state["inventory_active_upload_id"] = None
            st.session_state["inventory_scanned_rows"] = []
            st.session_state["inventory_export_path"] = None
            st.session_state["inventory_last_uploaded_hash"] = file_hash
            _reset_scan_sequence()
            upload_note = ""
            if _is_online_mode():
                try:
                    from services import inventory_db

                    _ensure_inventory_db_schema_once()
                    upload_id = inventory_db.save_inventory_snapshot(
                        df,
                        source_filename=uploaded_file.name,
                        file_hash=file_hash,
                    )
                    st.session_state["inventory_active_upload_id"] = upload_id
                    st.session_state["inventory_source"] = "database"
                    upload_note = f" Guardado en PostgreSQL (snapshot #{upload_id})."
                except Exception as exc:
                    st.warning(f"No se pudo guardar snapshot en PostgreSQL: {exc}")
            st.success(
                f"Archivo cargado: **{uploaded_file.name}** — {len(df):,} filas. "
                f"Pistoleo: {len(catalog['locations']):,} ubicaciones, "
                f"{len(catalog['skus']):,} SKU."
                f"{upload_note}"
            )
    except Exception as exc:
        st.error(f"No se pudo cargar el archivo: {exc}")

if _is_online_mode() and (st.session_state.get("inventory_df") is None):
    try:
        loaded = _try_load_latest_inventory_from_db()
        if loaded:
            st.info(
                f"Inventario cargado desde PostgreSQL: **{st.session_state['inventory_file_name']}** "
                "(último snapshot disponible)."
            )
    except Exception as exc:
        st.warning(f"No se pudo leer snapshot de inventario desde PostgreSQL: {exc}")

if not _inventory_ready():
    st.info("Cargue el archivo de inventario para habilitar el pistoleo.")
    st.stop()

source_label = "PostgreSQL" if st.session_state.get("inventory_source") == "database" else "Archivo local"
st.caption(f"Archivo activo: **{st.session_state['inventory_file_name']}** · Origen: **{source_label}**")

# --- Escaneo -------------------------------------------------------------------
ui.section_title("ESCANEO")

step = st.session_state["inventory_scan_step"]
catalog = _scan_catalog()

col_restart, col_hint = st.columns([1, 4])
with col_restart:
    if st.button("Reiniciar", type="secondary", use_container_width=True):
        _reset_scan_sequence()
        st.rerun()
with col_hint:
    st.caption(_scan_prompt())

scan_col_loc, scan_col_sku = st.columns(2)
with scan_col_loc:
    st.text_input(
        f"Location ({len(catalog.get('locations', set())):,} en archivo)",
        key="inventory_scan_location",
        placeholder="Escanee ubicación…",
        disabled=step != SCAN_STEP_LOCATION,
        on_change=_on_location_scanned,
    )
with scan_col_sku:
    st.text_input(
        f"SKU ({len(catalog.get('skus', set())):,} en archivo)",
        key="inventory_scan_sku",
        placeholder="Escanee SKU…",
        disabled=step != SCAN_STEP_SKU,
        on_change=_on_sku_scanned,
    )

st.markdown('<div class="inventory-scan-spacer"></div>', unsafe_allow_html=True)

c_loc, c_sku = st.columns(2)
with c_loc:
    ui.stat_card("UBICACIÓN", _display_value(st.session_state.get("inventory_scanned_location")))
with c_sku:
    ui.stat_card("SKU", _display_value(st.session_state.get("inventory_scanned_sku")))

st.markdown('<div class="inventory-cards-spacer"></div>', unsafe_allow_html=True)

if st.session_state.get("inventory_alert_message"):
    if st.session_state.get("inventory_alert_level") == "warning":
        st.warning(st.session_state["inventory_alert_message"])
    else:
        st.error(st.session_state["inventory_alert_message"])
    st.session_state["inventory_alert_message"] = None

if st.session_state.get("inventory_alert_play"):
    sound_kind = st.session_state.get("inventory_sound_kind", "error")
    if sound_kind == "success":
        _play_hidden_sound(_build_alert_tone_wav(freq=1200, duration_ms=120, volume=0.25))
    else:
        _play_hidden_sound(_build_alert_tone_wav(freq=880, duration_ms=220, volume=0.35))
    st.session_state["inventory_alert_play"] = False

# --- Capturas ------------------------------------------------------------------
ui.section_title("CAPTURAS")

scanned_rows = st.session_state["inventory_scanned_rows"]
df_scanned = _scanned_rows_dataframe(scanned_rows)

if df_scanned.empty:
    st.info("Aún no hay capturas. Complete ubicación → SKU para agregar filas.")
else:
    st.caption(f"Capturas: **{len(df_scanned)} / {AUTO_EXPORT_THRESHOLD}**")

    edited_captures = st.data_editor(
        df_scanned,
        num_rows="fixed",
        width="stretch",
        key="inventory_captures_editor",
        column_config={
            "Location": st.column_config.TextColumn("Location", disabled=True),
            "SKU": st.column_config.TextColumn("SKU", disabled=True),
            "Cases": st.column_config.NumberColumn("Cases", min_value=0.0, step=1.0, format="%.2f"),
            "Units": st.column_config.NumberColumn("Units", min_value=0.0, step=1.0, format="%.2f"),
            "Pallet QTY": st.column_config.NumberColumn(
                "Pallet QTY", min_value=0.0, step=1.0, format="%.2f"
            ),
        },
        hide_index=True,
    )
    _sync_captures_from_dataframe(edited_captures)
    df_scanned = edited_captures

    st.download_button(
        label="Descargar capturas",
        data=df_scanned.to_csv(index=False).encode("utf-8-sig"),
        file_name="inventory_capturas.csv",
        mime="text/csv",
        type="primary",
        use_container_width=True,
        key="inventory_download_captures",
    )

    if len(df_scanned) >= AUTO_EXPORT_THRESHOLD and st.session_state["inventory_export_path"] is None:
        export_path = export_scanned_rows_to_documents(df_scanned)
        st.session_state["inventory_export_path"] = str(export_path)

    if st.session_state["inventory_export_path"]:
        st.success(
            "Exportación automática completada "
            f"({AUTO_EXPORT_THRESHOLD}+ registros). "
            f"Archivo: **{st.session_state['inventory_export_path']}**"
        )

with st.expander("Vista previa del inventario cargado", expanded=False):
    df_preview = st.session_state["inventory_df"]
    st.dataframe(df_preview.head(100), width="stretch")
    st.caption(f"Mostrando hasta 100 de {len(df_preview):,} filas.")

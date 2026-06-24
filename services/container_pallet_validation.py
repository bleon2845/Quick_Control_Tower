"""
Cálculo de pallets mono- y multi-producto para líneas ASN (Containers).
"""

from __future__ import annotations

import json
import math
from collections import defaultdict
from dataclasses import dataclass, field
from typing import Any

import pandas as pd


@dataclass
class SkuPalletLine:
    sku: str
    product_name: str
    quantity_units: float
    units_per_carton: float | None
    units_per_pallet: float | None
    total_cartons: int | None
    mono_pallets: int
    cartons_per_mono_pallet: float | None
    remainder_units: float
    remainder_cartons: int | None
    warnings: list[str] = field(default_factory=list)


@dataclass
class AsnPalletValidation:
    client_id: int
    asn_id: int
    client_short_name: str
    po_reference: str
    mono_pallets: int
    multi_pallets: int
    mixed_pallet_capacity: float | None
    total_remainder_units: float
    lines: list[SkuPalletLine]
    warnings: list[str] = field(default_factory=list)


def _to_float(val: object) -> float | None:
    if val is None:
        return None
    try:
        if pd.isna(val):
            return None
    except TypeError:
        pass
    try:
        f = float(val)
        if math.isnan(f) or math.isinf(f):
            return None
        return f
    except (TypeError, ValueError):
        return None


def _parse_pallet_sizes_raw(raw: object) -> object | None:
    if raw is None:
        return None
    if isinstance(raw, (list, dict)):
        return raw
    if isinstance(raw, str):
        text = raw.strip()
        if not text:
            return None
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            return None
    try:
        if pd.isna(raw):
            return None
    except (TypeError, ValueError):
        pass
    return None


def _quantity_from_pallet_entry(entry: object) -> float | None:
    if not isinstance(entry, dict):
        return None
    norm = {str(k).strip().replace(".", "_").upper(): v for k, v in entry.items()}
    for key in ("QUANTITY", "QTY", "UNITS", "UNITSPERPALLET", "PALLETQUANTITY"):
        val = _to_float(norm.get(key))
        if val is not None and val > 0:
            return val
    return None


def parse_units_per_pallet(pallet_sizes_raw: object) -> float | None:
    """
    Extrae unidades por pallet desde ``PalletSizes`` (lista o dict de Mintsoft).

    Si hay varias configuraciones, usa la de mayor ``Quantity`` (capacidad estándar).
    """
    parsed = _parse_pallet_sizes_raw(pallet_sizes_raw)
    if parsed is None:
        return None

    quantities: list[float] = []
    if isinstance(parsed, list):
        for item in parsed:
            q = _quantity_from_pallet_entry(item)
            if q is not None:
                quantities.append(q)
    elif isinstance(parsed, dict):
        q = _quantity_from_pallet_entry(parsed)
        if q is not None:
            quantities.append(q)
        for key in ("PALLETSIZES", "ITEMS", "SIZES"):
            nested = parsed.get(key)
            if isinstance(nested, list):
                for item in nested:
                    q = _quantity_from_pallet_entry(item)
                    if q is not None:
                        quantities.append(q)

    if not quantities:
        return None
    return max(quantities)


def format_pallet_sizes_display(pallet_sizes_raw: object) -> str:
    units = parse_units_per_pallet(pallet_sizes_raw)
    if units is None:
        parsed = _parse_pallet_sizes_raw(pallet_sizes_raw)
        if parsed is None:
            return "—"
        return json.dumps(parsed, ensure_ascii=False)
    return f"{int(units) if units == int(units) else units:g} units/pallet"


def _line_quantity(row: dict[str, Any]) -> float:
    for key in (
        "item_quantityexpected",
        "ITEM_QUANTITYEXPECTED",
        "item_quantitybooked",
        "ITEM_QUANTITYBOOKED",
    ):
        val = _to_float(row.get(key))
        if val is not None and val > 0:
            return val
    return 0.0


def _compute_line(row: dict[str, Any]) -> SkuPalletLine:
    sku = str(row.get("item_sku") or row.get("ITEM_SKU") or "").strip()
    product_name = str(row.get("item_name") or row.get("ITEM_NAME") or "").strip()
    qty = _line_quantity(row)
    units_per_carton = _to_float(row.get("carton_quantity") or row.get("CARTON_QUANTITY"))
    units_per_pallet = parse_units_per_pallet(
        row.get("pallet_sizes") or row.get("PALLETSIZES")
    )

    warnings: list[str] = []
    if qty <= 0:
        warnings.append("Quantity is zero or missing")
    if units_per_carton is None or units_per_carton <= 0:
        warnings.append("Units / carton missing")
    if units_per_pallet is None or units_per_pallet <= 0:
        warnings.append("PalletSizes missing or invalid")

    total_cartons: int | None = None
    cartons_per_mono_pallet: float | None = None
    remainder_cartons: int | None = None
    mono_pallets = 0
    remainder_units = qty

    if (
        qty > 0
        and units_per_carton is not None
        and units_per_carton > 0
        and units_per_pallet is not None
        and units_per_pallet > 0
    ):
        total_cartons = int(math.ceil(qty / units_per_carton))
        mono_pallets = int(qty // units_per_pallet)
        remainder_units = qty - (mono_pallets * units_per_pallet)
        cartons_per_mono_pallet = units_per_pallet / units_per_carton
        if remainder_units > 0:
            remainder_cartons = int(math.ceil(remainder_units / units_per_carton))
        else:
            remainder_cartons = 0

    return SkuPalletLine(
        sku=sku or "—",
        product_name=product_name,
        quantity_units=qty,
        units_per_carton=units_per_carton,
        units_per_pallet=units_per_pallet,
        total_cartons=total_cartons,
        mono_pallets=mono_pallets,
        cartons_per_mono_pallet=cartons_per_mono_pallet,
        remainder_units=remainder_units,
        remainder_cartons=remainder_cartons,
        warnings=warnings,
    )


def validate_asn_pallets(asn_rows: pd.DataFrame) -> AsnPalletValidation:
    """Calcula pallets mono- y multi-producto para un ASN (varias líneas SKU)."""
    if asn_rows.empty:
        raise ValueError("ASN has no lines")

    first = asn_rows.iloc[0]
    client_id = int(first.get("client_id") or 0)
    asn_id = int(first.get("asn_id") or 0)
    client_short_name = str(first.get("client_short_name") or "").strip()
    po_reference = str(first.get("po_reference") or "").strip()

    lines = [_compute_line(dict(row)) for _, row in asn_rows.iterrows()]
    mono_total = sum(line.mono_pallets for line in lines)

    remainders = [
        line
        for line in lines
        if line.remainder_units > 0
        and line.units_per_pallet is not None
        and line.units_per_pallet > 0
    ]
    total_remainder = sum(line.remainder_units for line in remainders)

    capacities = [
        line.units_per_pallet
        for line in lines
        if line.units_per_pallet is not None and line.units_per_pallet > 0
    ]
    mixed_capacity = max(capacities) if capacities else None

    multi_total = 0
    if total_remainder > 0 and mixed_capacity is not None:
        multi_total = int(math.ceil(total_remainder / mixed_capacity))

    warnings: list[str] = []
    if not capacities:
        warnings.append("No valid PalletSizes on any SKU for this ASN")
    if any(line.warnings for line in lines):
        warnings.append("Some SKU lines have missing carton or pallet data")

    return AsnPalletValidation(
        client_id=client_id,
        asn_id=asn_id,
        client_short_name=client_short_name,
        po_reference=po_reference,
        mono_pallets=mono_total,
        multi_pallets=multi_total,
        mixed_pallet_capacity=mixed_capacity,
        total_remainder_units=total_remainder,
        lines=lines,
        warnings=warnings,
    )


def validation_to_detail_dataframe(result: AsnPalletValidation) -> pd.DataFrame:
    rows = []
    for line in result.lines:
        rows.append(
            {
                "SKU": line.sku,
                "Product": line.product_name,
                "Qty (units)": line.quantity_units,
                "Units / pallet": line.units_per_pallet,
                "Units / carton": line.units_per_carton,
                "Total cartons": line.total_cartons,
                "Mono pallets": line.mono_pallets,
                "Cartons / mono pallet": (
                    round(line.cartons_per_mono_pallet, 2)
                    if line.cartons_per_mono_pallet is not None
                    else None
                ),
                "Remainder units": line.remainder_units,
                "Remainder cartons": line.remainder_cartons,
                "Notes": "; ".join(line.warnings) if line.warnings else "",
            }
        )
    return pd.DataFrame(rows)


def _asn_multi_pallets(lines: list[SkuPalletLine]) -> tuple[int, float | None]:
    total_remainder = sum(
        line.remainder_units
        for line in lines
        if line.remainder_units > 0
        and line.units_per_pallet is not None
        and line.units_per_pallet > 0
    )
    capacities = [
        line.units_per_pallet
        for line in lines
        if line.units_per_pallet is not None and line.units_per_pallet > 0
    ]
    mixed_capacity = max(capacities) if capacities else None
    multi_total = 0
    if total_remainder > 0 and mixed_capacity is not None:
        multi_total = int(math.ceil(total_remainder / mixed_capacity))
    return multi_total, mixed_capacity


def apply_pallet_calculations_to_records(
    records: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """
    Enriquece filas upsert con métricas de pallet por SKU y totales por ASN.

    Espera claves ``client_id``, ``asn_id``, ``item_sku``, cantidades, ``carton_quantity``,
    ``pallet_sizes``.
    """
    if not records:
        return records

    buckets: dict[tuple[Any, Any], list[dict[str, Any]]] = defaultdict(list)
    for rec in records:
        buckets[(rec.get("client_id"), rec.get("asn_id"))].append(rec)

    enriched: list[dict[str, Any]] = []
    for group_records in buckets.values():
        lines = [_compute_line(rec) for rec in group_records]
        asn_mono_total = sum(line.mono_pallets for line in lines)
        asn_multi_total, _ = _asn_multi_pallets(lines)

        for rec, line in zip(group_records, lines):
            out = dict(rec)
            out["units_per_pallet"] = line.units_per_pallet
            out["calc_quantity_units"] = line.quantity_units
            out["calc_total_cartons"] = line.total_cartons
            out["calc_mono_pallets"] = line.mono_pallets
            out["calc_cartons_per_mono_pallet"] = line.cartons_per_mono_pallet
            out["calc_remainder_units"] = line.remainder_units
            out["calc_remainder_cartons"] = line.remainder_cartons
            out["asn_mono_pallets_total"] = asn_mono_total
            out["asn_multi_pallets"] = asn_multi_total
            enriched.append(out)

    return enriched

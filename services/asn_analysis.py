import pandas as pd

# NEW FUNCTIONS TO INBOUND_CLIENT_KPIS.py ===================================================================================================================

# Funtion to calculate count and sum of columns
def calculate_poreference_on_time_summary(
    df: pd.DataFrame,
    order_column: str = "POREFERENCE",
    status_column: str = "ON_TIME",
    type_column: str = "TYPE",
) -> dict:
    def calculate_quantity_received_pct(quantity_expected: float, quantity_received: float) -> float:
        expected_value = pd.to_numeric(pd.Series([quantity_expected]), errors="coerce").fillna(0).iloc[0]
        received_value = pd.to_numeric(pd.Series([quantity_received]), errors="coerce").fillna(0).iloc[0]
        if expected_value <= 0:
            return 0
        return round((received_value / expected_value) * 100, 1)

    required_columns = [order_column, status_column]
    missing_columns = [col for col in required_columns if col not in df.columns]
    if missing_columns:
        raise ValueError(f"Missing required columns: {missing_columns}")

    working_df = df.copy()
    working_df = working_df.dropna(subset=[order_column])
    working_df[order_column] = working_df[order_column].astype("string").str.strip()
    working_df = working_df[working_df[order_column] != ""]

    working_df[status_column] = (
        working_df[status_column]
        .astype("string")
        .str.upper()
        .str.strip()
    )

    valid_statuses = {"ON TIME", "LATE"}  # Expected normalized statuses
    working_df = working_df[working_df[status_column].isin(valid_statuses)]
    if working_df.empty:
        return {
            "total_orders": 0,
            "on_time_orders": 0,
            "late_orders": 0,
            "on_time_pct": 0,
            "late_pct": 0,
            "quantity_expected": 0,
            "quantity_received": 0,
            "quantity_received_pct": 0,
            "quantity_pending": 0,
            "total_lines": 0,
        }

    for quantity_column in ["QUANTITYEXPECTED", "QUANTITYBOOKED", "QUANTITYEXPECTEDLEFT"]:
        if quantity_column in working_df.columns:
            working_df[quantity_column] = pd.to_numeric(
                working_df[quantity_column],
                errors="coerce"
            ).fillna(0)

    if type_column in working_df.columns:
        working_df[type_column] = (
            working_df[type_column]
            .astype("string")
            .str.upper()
            .str.strip()
        )

    def resolve_order_status(status_series: pd.Series) -> str | None:
        statuses = set(status_series.dropna().tolist())
        if "LATE" in statuses:
            return "Late"
        if "ON TIME" in statuses:
            return "On Time"
        return None

    order_level_df = (
        working_df
        .groupby(order_column, as_index=False, dropna=False)
        .agg(
            ORDER_STATUS=(status_column, resolve_order_status),
        )
    )

    total_orders = int(order_level_df[order_column].nunique())
    on_time_orders = int((order_level_df["ORDER_STATUS"] == "On Time").sum())
    late_orders = int((order_level_df["ORDER_STATUS"] == "Late").sum())

    on_time_pct = round((on_time_orders / total_orders) * 100, 1) if total_orders > 0 else 0
    late_pct = round((late_orders / total_orders) * 100, 1) if total_orders > 0 else 0
    quantity_expected = float(working_df["QUANTITYEXPECTED"].sum()) if "QUANTITYEXPECTED" in working_df.columns else 0
    quantity_received = float(working_df["QUANTITYBOOKED"].sum()) if "QUANTITYBOOKED" in working_df.columns else 0
    quantity_received_pct = calculate_quantity_received_pct(quantity_expected, quantity_received)
    quantity_pending = float(working_df["QUANTITYEXPECTEDLEFT"].sum()) if "QUANTITYEXPECTEDLEFT" in working_df.columns else 0
    total_lines = int(working_df["SKU"].notna().sum()) if "SKU" in working_df.columns else 0

    return {
        "total_orders": total_orders,
        "on_time_orders": on_time_orders,
        "late_orders": late_orders,
        "on_time_pct": on_time_pct,
        "late_pct": late_pct,
        "quantity_expected": round(quantity_expected, 2),
        "quantity_received": round(quantity_received, 2),
        "quantity_received_pct": quantity_received_pct,
        "quantity_pending": round(quantity_pending, 2),
        "total_lines": total_lines,
    }

# Function to calculate the same POREFERENCE on-time summary split by TYPE
def calculate_poreference_on_time_summary_by_type(
    df: pd.DataFrame,
    order_column: str = "POREFERENCE",
    status_column: str = "ON_TIME",
    type_column: str = "TYPE",
) -> dict:
    """
    Calculate the same POREFERENCE on-time summary split by TYPE.
    Returns:
    {
        "NORMAL": {...same keys as calculate_poreference_on_time_summary...},
        "RETURN": {...same keys as calculate_poreference_on_time_summary...},
    }
    """
    if type_column not in df.columns:
        raise ValueError(f"Missing required columns: [{type_column}]")

    type_targets = ["NORMAL", "RETURN"]
    working_df = df.copy()
    working_df[type_column] = (
        working_df[type_column]
        .astype("string")
        .str.upper()
        .str.strip()
    )

    summary_by_type: dict[str, dict] = {}

    for current_type in type_targets:
        df_type = working_df[working_df[type_column] == current_type].copy()
        summary_by_type[current_type] = calculate_poreference_on_time_summary(
            df_type,
            order_column=order_column,
            status_column=status_column,
            type_column=type_column,
        )

    return summary_by_type

# Funtion to calculate expected vs received quantities by period and use in graphs
def calculate_expected_vs_received_by_period(
    df: pd.DataFrame,
    date_column: str = "ESTIMATEDDELIVERY",
    expected_column: str = "QUANTITYEXPECTED",
    received_column: str = "QUANTITYBOOKED",
    period: str = "month",
) -> pd.DataFrame:
    """
    Build historical expected vs received quantities by period.
    period can be: day, week, month
    """
    if df is None or df.empty:
        return pd.DataFrame(columns=["PERIOD", "QUANTITY_EXPECTED", "QUANTITY_RECEIVED"])

    required_columns = [date_column, expected_column, received_column]
    missing_columns = [col for col in required_columns if col not in df.columns]
    if missing_columns:
        raise ValueError(f"Missing required columns: {missing_columns}")

    working_df = df.copy()
    working_df[date_column] = pd.to_datetime(working_df[date_column], errors="coerce")
    working_df[expected_column] = pd.to_numeric(working_df[expected_column], errors="coerce").fillna(0)
    working_df[received_column] = pd.to_numeric(working_df[received_column], errors="coerce").fillna(0)
    working_df = working_df.dropna(subset=[date_column])

    period = str(period).lower().strip()
    if period == "day":
        working_df["PERIOD"] = working_df[date_column].dt.strftime("%Y-%m-%d")
    elif period == "week":
        iso = working_df[date_column].dt.isocalendar()
        working_df["PERIOD"] = iso["year"].astype(str) + "-W" + iso["week"].astype(str).str.zfill(2)
    elif period == "month":
        working_df["PERIOD"] = working_df[date_column].dt.to_period("M").astype(str)
    else:
        raise ValueError("period must be 'day', 'week', or 'month'")

    result_df = (
        working_df
        .groupby("PERIOD", as_index=False)
        .agg(
            QUANTITY_EXPECTED=(expected_column, "sum"),
            QUANTITY_RECEIVED=(received_column, "sum"),
        )
        .sort_values("PERIOD")
        .reset_index(drop=True)
    )

    result_df["QUANTITY_EXPECTED"] = result_df["QUANTITY_EXPECTED"].round(2)
    result_df["QUANTITY_RECEIVED"] = result_df["QUANTITY_RECEIVED"].round(2)
    return result_df


# Funtion to calculate expected vs received quantities by period and type and use in graphs
def calculate_expected_vs_received_by_period(
    df: pd.DataFrame,
    date_column: str = "ESTIMATEDDELIVERY",
    expected_column: str = "QUANTITYEXPECTED",
    received_column: str = "QUANTITYBOOKED",
    period: str = "month",
    type_column: str = "TYPE",
    type_filter: str | None = None,
) -> pd.DataFrame:
    if df is None or df.empty:
        return pd.DataFrame(columns=["PERIOD", "QUANTITY_EXPECTED", "QUANTITY_RECEIVED"])

    required_columns = [date_column, expected_column, received_column]
    missing_columns = [col for col in required_columns if col not in df.columns]
    if missing_columns:
        raise ValueError(f"Missing required columns: {missing_columns}")

    working_df = df.copy()
    if type_filter and type_column in working_df.columns:
        normalized_type = str(type_filter).upper().strip()
        working_df[type_column] = working_df[type_column].astype("string").str.upper().str.strip()
        working_df = working_df[working_df[type_column] == normalized_type]

    working_df[date_column] = pd.to_datetime(working_df[date_column], errors="coerce")
    working_df[expected_column] = pd.to_numeric(working_df[expected_column], errors="coerce").fillna(0)
    working_df[received_column] = pd.to_numeric(working_df[received_column], errors="coerce").fillna(0)
    working_df = working_df.dropna(subset=[date_column])

    period = str(period).lower().strip()
    if period == "day":
        working_df["PERIOD"] = working_df[date_column].dt.strftime("%Y-%m-%d")
    elif period == "week":
        iso = working_df[date_column].dt.isocalendar()
        working_df["PERIOD"] = iso["year"].astype(str) + "-W" + iso["week"].astype(str).str.zfill(2)
    elif period == "month":
        working_df["PERIOD"] = working_df[date_column].dt.to_period("M").astype(str)
    else:
        raise ValueError("period must be 'day', 'week', or 'month'")

    result_df = (
        working_df
        .groupby("PERIOD", as_index=False)
        .agg(
            QUANTITY_EXPECTED=(expected_column, "sum"),
            QUANTITY_RECEIVED=(received_column, "sum"),
        )
        .sort_values("PERIOD")
        .reset_index(drop=True)
    )
    result_df["QUANTITY_EXPECTED"] = result_df["QUANTITY_EXPECTED"].round(2)
    result_df["QUANTITY_RECEIVED"] = result_df["QUANTITY_RECEIVED"].round(2)
    return result_df

# Funtion to calculate orders on time by period and use in graphs
def calculate_orders_on_time_by_period(
    df: pd.DataFrame,
    date_column: str = "ESTIMATEDDELIVERY",
    order_column: str = "POREFERENCE",
    status_column: str = "ON_TIME",
    period: str = "month",
    type_column: str = "TYPE",
    type_filter: str | None = None,
) -> pd.DataFrame:
    if df is None or df.empty:
        return pd.DataFrame(
            columns=["PERIOD", "TOTAL_ORDERS", "ON_TIME_ORDERS", "LATE_ORDERS", "ON_TIME_PCT"]
        )

    required_columns = [date_column, order_column, status_column]
    missing_columns = [col for col in required_columns if col not in df.columns]
    if missing_columns:
        raise ValueError(f"Missing required columns: {missing_columns}")

    working_df = df.copy()
    if type_filter and type_column in working_df.columns:
        normalized_type = str(type_filter).upper().strip()
        working_df[type_column] = working_df[type_column].astype("string").str.upper().str.strip()
        working_df = working_df[working_df[type_column] == normalized_type]

    working_df[date_column] = pd.to_datetime(working_df[date_column], errors="coerce")
    working_df[order_column] = working_df[order_column].astype("string").str.strip()
    working_df[status_column] = working_df[status_column].astype("string").str.upper().str.strip()
    working_df = working_df.dropna(subset=[date_column, order_column])
    working_df = working_df[working_df[order_column] != ""]
    working_df = working_df[working_df[status_column].isin({"ON TIME", "LATE"})]

    period = str(period).lower().strip()
    if period == "day":
        working_df["PERIOD"] = working_df[date_column].dt.strftime("%Y-%m-%d")
    elif period == "week":
        iso = working_df[date_column].dt.isocalendar()
        working_df["PERIOD"] = iso["year"].astype(str) + "-W" + iso["week"].astype(str).str.zfill(2)
    elif period == "month":
        working_df["PERIOD"] = working_df[date_column].dt.to_period("M").astype(str)
    else:
        raise ValueError("period must be 'day', 'week', or 'month'")

    if working_df.empty:
        return pd.DataFrame(
            columns=["PERIOD", "TOTAL_ORDERS", "ON_TIME_ORDERS", "LATE_ORDERS", "ON_TIME_PCT"]
        )

    def resolve_order_status(status_series: pd.Series) -> str | None:
        statuses = set(status_series.dropna().tolist())
        if "LATE" in statuses:
            return "LATE"
        if "ON TIME" in statuses:
            return "ON TIME"
        return None

    order_period_df = (
        working_df
        .groupby(["PERIOD", order_column], as_index=False, dropna=False)
        .agg(ORDER_STATUS=(status_column, resolve_order_status))
    )

    result_df = (
        order_period_df
        .groupby("PERIOD", as_index=False)
        .agg(
            TOTAL_ORDERS=(order_column, "nunique"),
            ON_TIME_ORDERS=("ORDER_STATUS", lambda s: int((s == "ON TIME").sum())),
            LATE_ORDERS=("ORDER_STATUS", lambda s: int((s == "LATE").sum())),
        )
        .sort_values("PERIOD")
        .reset_index(drop=True)
    )

    result_df["ON_TIME_PCT"] = 0.0
    valid_mask = result_df["TOTAL_ORDERS"] > 0
    result_df.loc[valid_mask, "ON_TIME_PCT"] = (
        result_df.loc[valid_mask, "ON_TIME_ORDERS"] /
        result_df.loc[valid_mask, "TOTAL_ORDERS"] * 100
    ).round(1)
    return result_df


LATE_ASN_TABLE_COLUMNS = (
    "ID",
    "POREFERENCE",
    "TYPE",
    "BOOKEDINDATE",
    "QUANTITYEXPECTED",
    "QUANTITYBOOKED",
    "ASNSTATUS",
)


def _normalize_on_time_series(series: pd.Series) -> pd.Series:
    return series.astype("string").str.upper().str.strip()


def _resolve_group_on_time_status(status_series: pd.Series) -> str | None:
    statuses = set(_normalize_on_time_series(status_series).dropna().tolist())
    if "LATE" in statuses:
        return "LATE"
    if "ON TIME" in statuses:
        return "ON TIME"
    return None


def _asn_status_column(df: pd.DataFrame) -> str | None:
    if "ASNSTATUS" in df.columns:
        return "ASNSTATUS"
    if "ASNSTATUS_NAME" in df.columns:
        return "ASNSTATUS_NAME"
    return None


def build_late_asn_table(
    df: pd.DataFrame,
    *,
    id_column: str = "ID",
    status_column: str = "ON_TIME",
    type_filter: str | None = None,
) -> pd.DataFrame:
    """ASN con al menos una línea en estado LATE (mismos criterios que el KPI on-time)."""
    empty = pd.DataFrame(columns=list(LATE_ASN_TABLE_COLUMNS))
    if df is None or df.empty:
        return empty

    required = {id_column, status_column}
    if not required.issubset(df.columns):
        return empty

    work = df.copy()
    if type_filter and "TYPE" in work.columns:
        work["TYPE"] = work["TYPE"].astype("string").str.upper().str.strip()
        work = work[work["TYPE"] == str(type_filter).upper().strip()]

    work[status_column] = _normalize_on_time_series(work[status_column])
    work = work[work[status_column].isin({"ON TIME", "LATE"})]
    if work.empty:
        return empty

    for quantity_column in ("QUANTITYEXPECTED", "QUANTITYBOOKED"):
        if quantity_column in work.columns:
            work[quantity_column] = pd.to_numeric(work[quantity_column], errors="coerce").fillna(0)

    asn_status_col = _asn_status_column(work)
    agg_spec: dict[str, tuple[str, str]] = {
        "POREFERENCE": ("POREFERENCE", "first"),
        "TYPE": ("TYPE", "first"),
        "BOOKEDINDATE": ("BOOKEDINDATE", "first"),
        "QUANTITYEXPECTED": ("QUANTITYEXPECTED", "sum"),
        "QUANTITYBOOKED": ("QUANTITYBOOKED", "sum"),
        "_ASN_ON_TIME": (status_column, _resolve_group_on_time_status),
    }
    if asn_status_col:
        agg_spec["ASNSTATUS"] = (asn_status_col, "first")

    asn_level = work.groupby(id_column, as_index=False, dropna=False).agg(**agg_spec)
    late_asns = asn_level[asn_level["_ASN_ON_TIME"] == "LATE"].drop(columns=["_ASN_ON_TIME"])
    late_asns = late_asns.rename(columns={id_column: "ID"})
    late_asns = late_asns.sort_values("BOOKEDINDATE", ascending=False, na_position="last")

    for column in LATE_ASN_TABLE_COLUMNS:
        if column not in late_asns.columns:
            late_asns[column] = None

    return late_asns[list(LATE_ASN_TABLE_COLUMNS)].reset_index(drop=True)


def client_has_product_images(
    df: pd.DataFrame,
    image_column: str = "ITEM_PRODUCTIMAGEURL",
) -> bool:
    if df is None or df.empty or image_column not in df.columns:
        return False
    values = df[image_column].astype("string").str.strip()
    has_image = values.notna() & (values != "") & (values.str.lower() != "nan")
    return bool(has_image.any())


def build_top_received_products_table(
    df: pd.DataFrame,
    *,
    top_n: int = 3,
    sku_column: str = "SKU",
    image_column: str = "ITEM_PRODUCTIMAGEURL",
    quantity_column: str = "QUANTITYBOOKED",
    id_column: str = "ID",
    type_filter: str | None = None,
) -> pd.DataFrame:
    """Top productos recibidos (unidades y ASNs distintos) cuando hay URL de imagen."""
    empty = pd.DataFrame(
        columns=["IMAGE_URL", "SKU", "PRODUCT_NAME", "UNITS_RECEIVED", "ASN_COUNT"]
    )
    if df is None or df.empty or not client_has_product_images(df, image_column=image_column):
        return empty

    work = df.copy()
    if type_filter and "TYPE" in work.columns:
        work["TYPE"] = work["TYPE"].astype("string").str.upper().str.strip()
        work = work[work["TYPE"] == str(type_filter).upper().strip()]

    if sku_column not in work.columns or id_column not in work.columns:
        return empty

    image_mask = work[image_column].astype("string").str.strip()
    image_mask = image_mask.notna() & (image_mask != "") & (image_mask.str.lower() != "nan")
    work = work[image_mask].copy()
    if work.empty:
        return empty

    work[quantity_column] = pd.to_numeric(work[quantity_column], errors="coerce").fillna(0)
    work[sku_column] = work[sku_column].astype("string").str.strip()
    work = work[work[sku_column].notna() & (work[sku_column] != "")]
    if work.empty:
        return empty

    def _first_image_url(series: pd.Series) -> str | None:
        for value in series:
            text = str(value).strip() if value is not None else ""
            if text and text.lower() != "nan":
                return text
        return None

    def _first_non_empty_text(series: pd.Series) -> str | None:
        for value in series:
            text = str(value).strip() if value is not None else ""
            if text and text.lower() != "nan":
                return text
        return None

    name_column = next(
        (col for col in ("ITEM_NAME", "NAME", "ITEM_DESCRIPTION", "DESCRIPTION") if col in work.columns),
        None,
    )
    agg_spec: dict[str, tuple[str, object]] = {
        "IMAGE_URL": (image_column, _first_image_url),
        "UNITS_RECEIVED": (quantity_column, "sum"),
        "ASN_COUNT": (id_column, "nunique"),
    }
    if name_column:
        agg_spec["PRODUCT_NAME"] = (name_column, _first_non_empty_text)

    ranked = (
        work.groupby(sku_column, as_index=False, dropna=False)
        .agg(**agg_spec)
        .rename(columns={sku_column: "SKU"})
        .sort_values(["UNITS_RECEIVED", "ASN_COUNT"], ascending=[False, False])
        .head(top_n)
    )
    if "PRODUCT_NAME" not in ranked.columns:
        ranked["PRODUCT_NAME"] = None

    ranked["UNITS_RECEIVED"] = ranked["UNITS_RECEIVED"].round(0)
    ranked["ASN_COUNT"] = ranked["ASN_COUNT"].astype(int)
    return ranked.reset_index(drop=True)

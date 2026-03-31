import pandas as pd


EXCLUDED_ORDER_STATUS = {"CANCELLED", "DESPATCHED"}


def get_daily_status_dataframe(dataframe: pd.DataFrame) -> pd.DataFrame:
    if "Order Status" not in dataframe.columns:
        raise ValueError("Missing required column: Order Status")

    df = dataframe.copy()

    order_status = (
        df["Order Status"]
        .astype("string")
        .str.strip()
        .str.upper()
    )

    filtered_df = df.loc[~order_status.isin(EXCLUDED_ORDER_STATUS)].copy()

    return filtered_df

def build_planning_summary(dataframe: pd.DataFrame) -> pd.DataFrame:
    required_columns = ["ClientShortName", "Order Status", "Planning"]
    missing_columns = [col for col in required_columns if col not in dataframe.columns]

    if missing_columns:
        raise ValueError(f"Missing required columns for planning summary: {missing_columns}")

    summary_df = (
        dataframe
        .groupby(["ClientShortName", "Planning", "Order Status"])
        .size()
        .reset_index(name="Orders")
    )

    pivot_df = (
        summary_df
        .pivot_table(
            index=["ClientShortName", "Planning"],
            columns="Order Status",
            values="Orders",
            aggfunc="sum",
            fill_value=0
        )
        .reset_index()
    )

    status_columns = [
        col for col in pivot_df.columns
        if col not in ["ClientShortName", "Planning"]
    ]

    pivot_df["Grand Total"] = pivot_df[status_columns].sum(axis=1)

    ordered_columns = ["ClientShortName", "Planning"] + status_columns + ["Grand Total"]
    pivot_df = pivot_df[ordered_columns]

    return pivot_df

def build_planning_totals(dataframe: pd.DataFrame) -> pd.DataFrame:
    required_columns = ["ClientShortName", "Planning"]
    missing_columns = [col for col in required_columns if col not in dataframe.columns]

    if missing_columns:
        raise ValueError(f"Missing required columns for planning totals: {missing_columns}")

    totals_df = (
        dataframe
        .groupby(["ClientShortName", "Planning"])
        .size()
        .reset_index(name="Orders")
    )

    return totals_df

def build_planning_kpis(dataframe: pd.DataFrame) -> dict:
    same_day_count = int((dataframe["Planning"] == "Same Day").sum())
    next_day_count = int((dataframe["Planning"] == "Next Day").sum())
    total_orders = int(len(dataframe))

    return {
        "total_orders": total_orders,
        "same_day_orders": same_day_count,
        "next_day_orders": next_day_count,
    }



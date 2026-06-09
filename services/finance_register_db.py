"""Carga del registro consolidado QuickBooks desde PostgreSQL."""

from __future__ import annotations

import pandas as pd
from sqlalchemy import text
from sqlalchemy.engine import Engine

from services.database import engine
from services.finance_business_line import assign_name_customer
from services.finance_db import ensure_finance_registers_schema

_LOAD_CONSOLIDATED_SQL = text(
    """
    SELECT
        date AS "Date",
        transaction_type AS "Transaction Type",
        num AS "Num",
        name AS "Name",
        memo_description AS "Memo/Description",
        account AS "Account",
        split AS "Split",
        amount AS "Amount",
        balance AS "Balance",
        entity AS "Entity",
        business_line AS "Business Line"
    FROM quickbooks
    ORDER BY date, entity, id
    """
)


def load_consolidated_register_from_db(*, eng: Engine | None = None) -> pd.DataFrame:
    """Reconstruye el registro consolidado almacenado en ``quickbooks``."""
    db = eng or engine
    ensure_finance_registers_schema(db)
    with db.connect() as conn:
        frame = pd.read_sql(_LOAD_CONSOLIDATED_SQL, conn)
    if frame.empty:
        return frame
    return assign_name_customer(frame)

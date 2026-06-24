"""Lectura del export Shipments Primus (misma grilla que File Primus, clave BOL#)."""

from __future__ import annotations

import pandas as pd

from services.finance_db import find_bol_column
from services.finance_primus_parser import parse_primus_file


def parse_shipments_primus_file(file_bytes: bytes, *, filename: str) -> pd.DataFrame:
    """
    Parsea Shipments Primus:
    - Primera fila descartada, encabezados en la segunda.
    - Requiere columna ``BOL#`` (o ``BOL``).
    """
    dataframe = parse_primus_file(file_bytes, filename=filename)
    find_bol_column(dataframe)
    return dataframe

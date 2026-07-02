"""In-memory finance upload session per authenticated user."""

from __future__ import annotations

from dataclasses import dataclass, field

import pandas as pd


@dataclass
class FinanceUploadSession:
    blue_jay: pd.DataFrame | None = None
    quick_logistics: pd.DataFrame | None = None
    primus: pd.DataFrame | None = None
    budget_pending: pd.DataFrame | None = None
    customer_pending: pd.DataFrame | None = None
    newcustomer_pending: pd.DataFrame | None = None
    last_pipeline: dict | None = None
    messages: list[str] = field(default_factory=list)


_sessions: dict[int, FinanceUploadSession] = {}


def get_session(user_id: int) -> FinanceUploadSession:
    if user_id not in _sessions:
        _sessions[user_id] = FinanceUploadSession()
    return _sessions[user_id]


def clear_downstream_from_blue_jay(session: FinanceUploadSession) -> None:
    session.quick_logistics = None
    session.primus = None
    session.last_pipeline = None


def clear_downstream_from_quick(session: FinanceUploadSession) -> None:
    session.primus = None
    session.last_pipeline = None


def clear_analysis_outputs(session: FinanceUploadSession) -> None:
    session.last_pipeline = None


def session_files_ready(session: FinanceUploadSession) -> bool:
    return (
        session.blue_jay is not None
        and not session.blue_jay.empty
        and session.quick_logistics is not None
        and not session.quick_logistics.empty
        and session.primus is not None
        and not session.primus.empty
    )


def dedupe_session_messages(session: FinanceUploadSession) -> None:
    session.messages = list(dict.fromkeys(session.messages))


def append_session_message(session: FinanceUploadSession, message: str) -> None:
    session.messages = [entry for entry in session.messages if entry != message]
    session.messages.append(message)

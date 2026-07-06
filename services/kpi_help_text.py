"""KPI measurement help text for API and documentation."""

from __future__ import annotations


def outbound_ontime_help(client_filter: str) -> tuple[str, str]:
    client = str(client_filter or "All").upper().strip()
    if client == "LANDERS":
        return (
            "How is the On-Time KPI calculated?",
            "For **LANDERS**, an order is **On Time** when picking finish (or despatch as fallback) "
            "meets the required dispatch date: before the required date, or on the required date "
            "before 18:00. Otherwise it is **Late**. Only **DESPATCHED** orders are measured.",
        )
    if client == "BENECASA":
        return (
            "How is the On-Time KPI calculated?",
            "For **BENECASA**, an order is **On Time** when creation-to-packed time is "
            "**2 business days or less** (TIMECREATIONUNTILPACKED). Only **DESPATCHED** orders are measured.",
        )
    return (
        "How is the On-Time KPI calculated?",
        "An order is **On Time** when picking finish is within **2 business days** from order creation "
        "(TIMECREATIONUNTILPACKED). Only **DESPATCHED** orders are measured.",
    )


def outbound_cutoff_help() -> tuple[str, str]:
    return (
        "How is the Cutoff On-Time KPI calculated?",
        "An order is **Late** for cutoff only when **ORDERDATE** is between **11:00 and 18:00** "
        "and **REQUIREDDESPATCHDATE** falls on the **same calendar day** as the order date. "
        "All other valid orders are **On Time** for cutoff. Only **DESPATCHED** orders are measured.",
    )


def inbound_ontime_help(client_filter: str) -> tuple[str, str]:
    client = str(client_filter or "All").upper().strip()
    client_line = f" for **{client}**" if client != "ALL" else ""
    return (
        "How is the On-Time KPI calculated?",
        f"Inbound On-Time{client_line} compares business days from estimated time to dock "
        "(or estimated delivery) to booked-in date: **NORMAL** ASNs must be within **2 business days**, "
        "**RETURN** ASNs within **7 business days**.",
    )

"""Estados de orden Mintsoft (``ORDERSTATUSID`` → nombre). Misma tabla que Outbound KPIs."""

ORDER_STATUS_BY_ID: dict[int, str] = {
    1: "NEW",
    2: "PRINTED",
    3: "CANCELLED",
    4: "DESPATCHED",
    5: "INVOICED",
    6: "INVOICEFAILED",
    7: "HOLDING",
    8: "FAILED",
    9: "ONBACKORDER",
    10: "AWAITINGCONFIRMATION",
    11: "AWAITINGDOCUMENTATION",
    12: "AWAITINGPAYMENT",
    13: "QUERYRAISED",
    14: "PACKANDHOLD",
    15: "AWAITINGPICKING",
    16: "PICKINGSTARTED",
    17: "PICKED",
    18: "FRAUDRISK",
    19: "PICKINGSKIPPED",
    20: "PACKED",
    21: "AWAITINGREPLEN",
    22: "PROCESSING",
    23: "REBINNED",
}

# Estados terminales: no se recalculan en refresh rutinario de analytics.
TERMINAL_ORDER_STATUS_IDS: tuple[int, ...] = (3, 4)  # CANCELLED, DESPATCHED
TERMINAL_ORDER_STATUS_NAMES: frozenset[str] = frozenset({"CANCELLED", "DESPATCHED"})

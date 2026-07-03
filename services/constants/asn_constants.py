ASN_DETAIL_RENAME_MAP = {
    "CLIENTSHORTNAME": "CLIENT",
    "SUPPLIER": "COMMENTS_SUPPLIER",
    "PRODUCTSUPPLIER": "SUPPLIER",
    "BOOKEDINDATE": "BOOKEDINCOMMENT",
    "ASNSTATUS_NAME": "ASNSTATUS",
    "ID": "ASNID",
    "ITEM_QUANTITYEXPECTED": "QUANTITYEXPECTED",
    "ITEM_QUANTITYRECEIEVED": "QUANTITYRECEIVED",
    "ITEM_QUANTITYBOOKED": "QUANTITYBOOKED",
    "ITEM_SKU": "SKU",
    "ITEM_EAN": "EAN_BARCODE",
    "ITEM_UPC": "UPC_BARCODE",
    "ITEM_NAME": "NAME",
}  # List to rename columns same ASN report from Mintsoft

# Estados ASN admitidos en mintsoft_asn_analytics y tabla de validación Inbound.
ANALYTICS_ALLOWED_ASN_STATUS_KEYS: frozenset[str] = frozenset(
    {"BOOKEDIN", "BOOKEDINPARTIAL", "PARTIALLYBOOKED"}
)

ANALYTICS_ALLOWED_ASN_STATUS_LABELS: tuple[str, ...] = (
    "BOOKEDIN",
    "BOOKEDIN-PARTIAL",
    "PARTIALLYBOOKED",
)


def normalize_asn_status_key(value: object) -> str | None:
    """Clave canónica: mayúsculas sin espacios, guiones ni underscores."""
    if value is None:
        return None
    if isinstance(value, dict):
        value = value.get("Name") or value.get("name")
    text_val = str(value).strip().upper()
    if not text_val:
        return None
    compact = "".join(ch for ch in text_val if ch not in " _-")
    return compact or None


def is_allowed_inbound_analytics_status(value: object) -> bool:
    """True si ``asn_status_name`` está en BOOKEDIN / BOOKEDIN-PARTIAL / PARTIALLYBOOKED."""
    key = normalize_asn_status_key(value)
    return bool(key and key in ANALYTICS_ALLOWED_ASN_STATUS_KEYS)
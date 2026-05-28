"""Constantes compartidas Outbound KPIs / pipeline analytics."""

from services.constants.order_constants import ORDER_STATUS_BY_ID

NAME_ORDER_STATUS = ORDER_STATUS_BY_ID

US_HOLIDAYS = [
    "01/01/2026", "01/19/2026", "02/16/2026", "05/25/2026", "06/19/2026",
    "07/03/2026", "09/07/2026", "10/12/2026", "11/11/2026", "11/26/2026", "12/25/2026",
    "01/01/2027", "01/18/2027", "02/15/2027", "05/31/2027", "06/18/2027",
    "07/05/2027", "09/06/2027", "10/11/2027", "11/11/2027", "11/25/2027", "12/24/2027",
    "12/31/2027", "01/17/2028", "02/21/2028", "05/29/2028", "06/19/2028",
    "07/04/2028", "09/04/2028", "10/09/2028", "11/10/2028", "11/23/2028", "12/25/2028",
    "01/01/2029", "01/15/2029", "02/19/2029", "05/28/2029", "06/19/2029",
    "07/04/2029", "09/03/2029", "10/08/2029", "11/12/2029", "11/22/2029", "12/25/2029",
    "01/01/2030", "01/21/2030", "02/18/2030", "05/27/2030", "06/19/2030",
    "07/04/2030", "09/02/2030", "10/14/2030", "11/11/2030", "11/28/2030", "12/25/2030",
]

ID_SHORTNAME_DICT: dict[int, str] = {
    48: "FOCO",
    30: "ABC COCINAS",
    35: "AI-RLB RETURN",
    34: "AIT WORDWIDE",
    10: "AJW",
    43: "ALICO",
    6: "ALONSO FORWAR",
    20: "ARGUS FOOD",
    32: "ARMAT",
    29: "BALTECO USA LLC",
    21: "BEYOND",
    49: "BRONCA",
    26: "CFS3PL",
    36: "CAPRICORN LOGISTICS INC",
    4: "CORDIALSA",
    58: "HITT",
    41: "DSV AIR & SEA INC",
    24: "EASY BUY INTERNATIONAL CORP",
    31: "EAZY BUY INTERNATIONAL",
    22: "EAZYCLICK",
    40: "EFL GLOABL LLC",
    18: "EXIMCARGO",
    38: "GGB SOLUTIONS LLC",
    51: "HIIT",
    47: "MCL",
    7: "INTERNATIONAL 3PL",
    28: "JANEL GROUP INC",
    12: "JUANVALDEZ",
    8: "KD NUTRA",
    57: "KERAMER",
    42: "LANDERS",
    37: "LUCAS FROZEN",
    14: "MAERSK",
    25: "MICMAC",
    46: "MS TRADING LLC",
    55: "New_Test",
    17: "NFCGC",
    13: "NOATUM",
    27: "OVERSEAS NVOCC CORP",
    53: "PARKING",
    16: "PLS",
    44: "PRIMO",
    5: "RICOH",
    45: "SALONIN",
    50: "SAYTEA",
    52: "BENECASA",
    33: "SIMONAS HOME",
    15: "CLICKEAT",
    3: "TEST CLIENT",
    56: "TEST_RECAMIER",
    11: "TRUSTSEAL",
    39: "TSJ LOGISTICS",
    19: "UNISTAR",
    23: "URBANIK",
    9: "VELABODY",
    54: "VIBEFARMA",
}

ONTIME_RULES_BY_CLIENT = {
    "LANDERS": {
        "type": "landers_required_or_cutoff",
        "required_date_column": "REQUIREDDESPATCHDATE",
        "evaluation_datetime_column": "PICKINGFINISHTIME_EFFECTIVE",
        "despatch_date_column": "DESPATCHDATE",
        "cutoff_hour": 18,
        "inclusive_required_comparison": True,
    },
    "BENECASA": {
        "type": "max_days",
        "source_days_column": "TIMECREATIONUNTILPACKED_DAYS",
        "max_days": 2,
    },
}

# Clientes sin regla explícita: máximo 2 días hábiles hasta fin de picking.
DEFAULT_ONTIME_RULE = {
    "type": "max_days",
    "source_days_column": "TIMECREATIONUNTILPACKED_DAYS",
    "max_days": 2,
}

LANDERS_CHANNEL_REMAP = {
    "API": "Distribuidores USA",
    "MANUAL INPUT": "Distribuidores USA",
}

COLUMNS_DELETE_API = [
    "CLIENT_CODE",
    "EXTERNALORDERREFERENCE",
    "SLAWARNINGDATE",
    "ADDRESS3",
    "PHONE",
    "MOBILE",
    "EMAIL",
    "COUNTRYID",
    "COUNTRY_LASTUPDATED",
    "COUNTRY_LASTUPDATEDBYUSER",
    "GIFTMESSAGES",
    "DELIVERYNOTES",
    "VATNUMBER",
    "EORINUMBER",
    "UKIMSNUMBER",
    "RFCNUMBER",
    "PIDNUMBER",
    "NUMBEROFPARCELS",
    "PART",
    "NUMBEROFPARTS",
    "COURIERSERVICETYPEID",
    "COURIERSERVICEID",
    "PIIREMOVED",
    "WAREHOUSE_CODE",
    "CHANNELID",
    "CHANNEL_ACTIVE",
    "CHANNEL_CLIENTID",
    "CHANNEL_ID",
    "CHANNEL_LASTUPDATED",
    "CHANNEL_LASTUPDATEDBYUSER",
    "CURRENCYID",
    "CURRENCY_CODE",
    "CURRENCY_ID",
    "CURRENCY_LASTUPDATED",
    "CURRENCY_LASTUPDATEDBYUSER",
    "RECIPIENTTYPE",
    "TAGS",
    "SOURCEORDERDATE",
    "_REQUESTED_CLIENT_ID",
    "TOTALITEMS",
    "ITEM_PRODUCTID",
    "ITEM_SOURCELINESUBTOTAL",
    "ITEM_SOURCELINETOTALTAX",
    "ITEM_SOURCELINETOTALDISCOUNT",
    "ITEM_SOURCELINETOTAL",
    "ITEM_ID",
]

DATETIME_COLUMNS_API = [
    "ATNEWDATE",
    "ORDERDATE",
    "DESPATCHDATE",
    "REQUIREDDESPATCHDATE",
    "PICKINGSTARTTIME",
    "PICKINGFINISHTIME",
]

NAMEVALUE_TARGET_NAMES = [
    "DespatchByUser",
    "PickingFinishTime",
    "PickingStartTime",
    "PickingType",
    "PickingUser",
    "SourceCourierServiceName",
]

HISTORICAL_DATE_COLUMN = "DESPATCHDATE"

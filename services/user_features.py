"""Feature catalog and per-user access (Phase B RBAC)."""
from __future__ import annotations

from typing import Any

from sqlalchemy import text
from sqlalchemy.engine import Connection, Engine

from services.database import get_engine

FeatureAccess = dict[str, Any]
FeatureCatalogItem = dict[str, Any]

CLIENT_YMS_ALLOWED = frozenset(
    {
        "view_board",
        "create_request",
        "update_driver",
        "cancel",
    }
)

CLIENT_FIXED_FEATURES: list[FeatureAccess] = [
    {
        "page_key": "customer_kpi",
        "feature_key": "inbound",
        "can_read": True,
        "can_write": False,
        "href": "/platform/customer-kpi/inbound",
    },
    {
        "page_key": "customer_kpi",
        "feature_key": "outbound",
        "can_read": True,
        "can_write": False,
        "href": "/platform/customer-kpi/outbound",
    },
]

CLIENT_YMS_DEFAULTS: list[FeatureAccess] = [
    {
        "page_key": "yms",
        "feature_key": "view_board",
        "can_read": True,
        "can_write": False,
        "href": "/platform/warehouse/yms",
    },
    {
        "page_key": "yms",
        "feature_key": "create_request",
        "can_read": True,
        "can_write": True,
        "href": "/platform/warehouse/yms/new",
    },
    {
        "page_key": "yms",
        "feature_key": "update_driver",
        "can_read": True,
        "can_write": True,
        "href": "/platform/warehouse/yms",
    },
]

CLIENT_DEFAULT_FEATURES: list[FeatureAccess] = [
    *CLIENT_FIXED_FEATURES,
    *CLIENT_YMS_DEFAULTS,
]


def _eng(engine: Engine | None = None) -> Engine:
    return engine or get_engine()


def list_feature_catalog(
    *,
    assignable_only: bool = False,
    engine: Engine | None = None,
) -> list[FeatureCatalogItem]:
    """Return active feature catalog rows."""
    clauses = ["is_active = TRUE"]
    if assignable_only:
        clauses.append("admin_only = FALSE")
    where = " AND ".join(clauses)
    sql = text(
        f"""
        SELECT page_key, feature_key, label_es, label_en, href,
               sort_order, allow_write, admin_only
        FROM app_feature_catalog
        WHERE {where}
        ORDER BY page_key, sort_order, feature_key
        """
    )
    with _eng(engine).connect() as conn:
        rows = conn.execute(sql).mappings().all()
    return [
        {
            "page_key": r["page_key"],
            "feature_key": r["feature_key"],
            "label_es": r["label_es"],
            "label_en": r["label_en"],
            "href": r["href"],
            "sort_order": int(r["sort_order"] or 0),
            "allow_write": bool(r["allow_write"]),
            "admin_only": bool(r["admin_only"]),
        }
        for r in rows
    ]


def get_user_feature_rows(
    user_id: int,
    *,
    conn: Connection | None = None,
    engine: Engine | None = None,
) -> list[FeatureAccess]:
    sql = text(
        """
        SELECT a.page_key, a.feature_key, a.can_read, a.can_write, c.href
        FROM app_user_feature_access a
        LEFT JOIN app_feature_catalog c
          ON c.page_key = a.page_key AND c.feature_key = a.feature_key
        WHERE a.user_id = :uid
        ORDER BY a.page_key, a.feature_key
        """
    )
    params = {"uid": int(user_id)}

    def _map(rows: Any) -> list[FeatureAccess]:
        return [
            {
                "page_key": r["page_key"],
                "feature_key": r["feature_key"],
                "can_read": bool(r["can_read"]),
                "can_write": bool(r["can_write"]),
                "href": r["href"],
            }
            for r in rows
        ]

    if conn is not None:
        return _map(conn.execute(sql, params).mappings().all())
    with _eng(engine).connect() as c:
        return _map(c.execute(sql, params).mappings().all())


def replace_user_features(
    user_id: int,
    features: list[dict[str, Any]],
    *,
    conn: Connection,
    preserve_admin_only: bool = True,
    client_yms_mode: bool = False,
) -> None:
    """Replace assignable feature rows for a user (Analyst).

    When ``preserve_admin_only`` is True (default), seeded admin-only grants are kept
    so existing company users are not locked out of Settings/KPI Settings on save.
    Pass False when leaving the Analyst role to clear every row.
    """
    if preserve_admin_only:
        conn.execute(
            text(
                """
                DELETE FROM app_user_feature_access a
                USING app_feature_catalog c
                WHERE a.user_id = :uid
                  AND a.page_key = c.page_key
                  AND a.feature_key = c.feature_key
                  AND c.admin_only = FALSE
                """
            ),
            {"uid": int(user_id)},
        )
        conn.execute(
            text(
                """
                DELETE FROM app_user_feature_access a
                WHERE a.user_id = :uid
                  AND NOT EXISTS (
                      SELECT 1 FROM app_feature_catalog c
                      WHERE c.page_key = a.page_key AND c.feature_key = a.feature_key
                  )
                """
            ),
            {"uid": int(user_id)},
        )
    else:
        conn.execute(
            text("DELETE FROM app_user_feature_access WHERE user_id = :uid"),
            {"uid": int(user_id)},
        )
    if not features:
        return

    catalog = {
        (r["page_key"], r["feature_key"]): r
        for r in conn.execute(
            text(
                """
                SELECT page_key, feature_key, allow_write, admin_only, is_active
                FROM app_feature_catalog
                WHERE is_active = TRUE
                """
            )
        ).mappings().all()
    }

    insert_sql = text(
        """
        INSERT INTO app_user_feature_access
            (user_id, page_key, feature_key, can_read, can_write)
        VALUES (:uid, :page_key, :feature_key, :can_read, :can_write)
        """
    )
    provided_by_key: dict[tuple[str, str], dict[str, Any]] = {}
    for raw in features:
        page_key = str(raw.get("page_key") or raw.get("pageKey") or "").strip()
        feature_key = str(raw.get("feature_key") or raw.get("featureKey") or "").strip()
        if not page_key or not feature_key:
            continue
        provided_by_key[(page_key, feature_key)] = raw

    rows_to_save = list(provided_by_key.values())
    if client_yms_mode:
        rows_to_save = []
        for feature_key in sorted(CLIENT_YMS_ALLOWED):
            raw = provided_by_key.get(("yms", feature_key), {})
            rows_to_save.append(
                {
                    "page_key": "yms",
                    "feature_key": feature_key,
                    "can_read": bool(raw.get("can_read") if "can_read" in raw else raw.get("canRead", False)),
                    "can_write": bool(raw.get("can_write") if "can_write" in raw else raw.get("canWrite", False)),
                }
            )

    for raw in rows_to_save:
        page_key = str(raw.get("page_key") or raw.get("pageKey") or "").strip()
        feature_key = str(raw.get("feature_key") or raw.get("featureKey") or "").strip()
        meta = catalog.get((page_key, feature_key))
        if not meta:
            continue
        # Admin UI may assign admin_only rows when preserve_admin_only is False.
        if meta["admin_only"] and preserve_admin_only:
            continue
        if client_yms_mode and (page_key != "yms" or feature_key not in CLIENT_YMS_ALLOWED):
            continue
        can_read = bool(
            raw["can_read"]
            if "can_read" in raw
            else raw["canRead"]
            if "canRead" in raw
            else True
        )
        can_write_raw = (
            raw["can_write"]
            if "can_write" in raw
            else raw["canWrite"]
            if "canWrite" in raw
            else False
        )
        can_write = bool(can_write_raw) and bool(meta["allow_write"])
        if not can_read and not can_write and not client_yms_mode:
            continue
        if can_write and not can_read:
            can_read = True
        conn.execute(
            insert_sql,
            {
                "uid": int(user_id),
                "page_key": page_key,
                "feature_key": feature_key,
                "can_read": can_read,
                "can_write": can_write,
            },
        )


def resolve_effective_features(
    *,
    user_type: str,
    profile_key: str | None,
    user_id: int | None = None,
    engine: Engine | None = None,
) -> dict[str, Any]:
    """
    Build the features payload for /api/auth/me and route guards.

    company_admin → full_access
    client → fixed inbound/outbound read
    company_analyst → rows from app_user_feature_access
    """
    ut = (user_type or "").strip().lower()
    pk = (profile_key or "").strip().lower() or None

    if ut == "company" and pk == "company_admin":
        return {
            "full_access": True,
            "items": [],
        }

    if ut == "client" or pk == "client_viewer":
        rows = get_user_feature_rows(int(user_id), engine=engine) if user_id is not None else []
        yms_rows = [
            item
            for item in rows
            if item.get("page_key") == "yms"
            and item.get("feature_key") in CLIENT_YMS_ALLOWED
            and (item.get("can_read") or item.get("can_write"))
        ]
        yms_items = yms_rows if any(item.get("page_key") == "yms" for item in rows) else list(CLIENT_YMS_DEFAULTS)
        return {
            "full_access": False,
            "items": [*CLIENT_FIXED_FEATURES, *yms_items],
        }

    items: list[FeatureAccess] = []
    if user_id is not None:
        items = get_user_feature_rows(int(user_id), engine=engine)
    return {
        "full_access": False,
        "items": items,
    }


def feature_allows(
    features: dict[str, Any] | None,
    page_key: str,
    feature_key: str,
    *,
    write: bool = False,
) -> bool:
    """Check if a features payload grants read or write on a catalog entry."""
    if not features:
        return False
    if features.get("full_access"):
        return True
    items = features.get("items") or []
    for item in items:
        if item.get("page_key") == page_key and item.get("feature_key") == feature_key:
            if write:
                return bool(item.get("can_write"))
            return bool(item.get("can_read") or item.get("can_write"))
    return False


def href_allows(
    features: dict[str, Any] | None,
    href: str,
    *,
    write: bool = False,
) -> bool:
    """Check access by platform href (prefix match on catalog href)."""
    if not features:
        return False
    if features.get("full_access"):
        return True
    path = (href or "").rstrip("/") or "/"
    items = features.get("items") or []
    for item in items:
        item_href = str(item.get("href") or "").rstrip("/")
        if not item_href:
            continue
        if path == item_href or path.startswith(item_href + "/"):
            if write:
                return bool(item.get("can_write"))
            return bool(item.get("can_read") or item.get("can_write"))
    return False

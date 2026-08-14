"""Cliente HTTP compartido Primus (Bearer JWT + paginación)."""

from __future__ import annotations

import math
import time
from typing import Any

import requests

from services.api.primus_auth import (
    get_primus_access_token,
    invalidate_primus_access_token,
)
from services.primus_config import PRIMUS_BASE_URL

DEFAULT_PAGE_LIMIT = 500
# Primus costquote devuelve HTTP 500 en paginas con ciertos registros corruptos.
MIN_PAGE_LIMIT = 1
FALLBACK_PAGE_LIMIT = 50
_REQUEST_TIMEOUT = 90
_GET_RETRIES = 3


def primus_get(
    path: str,
    *,
    params: dict[str, Any] | None = None,
    retry_on_401: bool = True,
) -> dict[str, Any]:
    """GET autenticado. Reintenta ante 401 (token) y 5xx intermitentes."""
    url = f"{PRIMUS_BASE_URL}/{path.lstrip('/')}"
    last_error: Exception | None = None

    for attempt in range(1, _GET_RETRIES + 1):
        token = get_primus_access_token()
        headers = {
            "Authorization": f"Bearer {token}",
            "Accept": "application/json",
        }
        response = requests.get(
            url,
            headers=headers,
            params=params,
            timeout=_REQUEST_TIMEOUT,
        )
        if response.status_code == 401 and retry_on_401:
            invalidate_primus_access_token()
            return primus_get(path, params=params, retry_on_401=False)

        try:
            data = response.json()
        except Exception as exc:
            last_error = ValueError(
                f"JSON inválido de {url} (HTTP {response.status_code}): "
                f"{response.text[:500]}"
            )
            if attempt < _GET_RETRIES and response.status_code >= 500:
                print(
                    f"Primus GET {path}: HTTP {response.status_code} no-JSON; "
                    f"reintento {attempt}/{_GET_RETRIES}..."
                )
                time.sleep(2.0 * attempt)
                continue
            raise last_error from exc

        if response.status_code >= 500 and attempt < _GET_RETRIES:
            print(
                f"Primus GET {path}: HTTP {response.status_code}; "
                f"reintento {attempt}/{_GET_RETRIES}..."
            )
            time.sleep(2.0 * attempt)
            last_error = ConnectionError(
                f"Primus GET {url} HTTP {response.status_code}: {data}"
            )
            continue

        if response.status_code >= 400:
            raise ConnectionError(
                f"Primus GET {url} HTTP {response.status_code}: {data}"
            )

        if not isinstance(data, dict):
            raise ValueError(f"Respuesta Primus no-objeto en {url}: {type(data)}")
        return data

    if last_error is not None:
        raise last_error
    raise ConnectionError(f"Primus GET {url} falló sin detalle")


def _extract_page(payload: dict[str, Any]) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Normaliza ``data.results`` + ``data.pagingDetails``."""
    data = payload.get("data")
    if not isinstance(data, dict):
        results = payload.get("results")
        paging = payload.get("pagingDetails") or {}
        if isinstance(results, list):
            return [r for r in results if isinstance(r, dict)], (
                paging if isinstance(paging, dict) else {}
            )
        raise ValueError(f"Estructura Primus inesperada: {payload!r}"[:800])

    results = data.get("results")
    if results is None:
        results = []
    if not isinstance(results, list):
        raise ValueError(f"results no es lista: {type(results)}")

    paging = data.get("pagingDetails") or {}
    if not isinstance(paging, dict):
        paging = {}
    return [r for r in results if isinstance(r, dict)], paging


def _page_record_bounds(page: int, limit: int) -> tuple[int, int]:
    """Rango 0-indexed [start, end) de registros para ``page`` / ``limit``."""
    start = (page - 1) * limit
    end = page * limit
    return start, end


def _fetch_page_range(
    path: str,
    *,
    base_params: dict[str, Any],
    page: int,
    limit: int,
    label: str,
) -> tuple[list[dict[str, Any]], dict[str, Any], bool]:
    """
    Trae una pagina. Si Primus responde 500, divide el rango con ``limit`` menor.

    Retorna ``(rows, paging, direct)`` donde ``direct=True`` solo si la pagina se
    obtuvo sin fallback (el paging es fiable para el ``limit`` pedido).
    """
    params = {**base_params, "page": page, "limit": limit}
    try:
        payload = primus_get(path, params=params)
        rows, paging = _extract_page(payload)
        return rows, paging, True
    except ConnectionError as exc:
        if "500" not in str(exc):
            raise

        if limit <= MIN_PAGE_LIMIT:
            print(
                f"{label}: registro en pagina {page} omitido "
                f"(Primus HTTP 500; dato corrupto en origen)"
            )
            return [], {}, False

        smaller = max(MIN_PAGE_LIMIT, limit // 2)
        start, end = _page_record_bounds(page, limit)
        sub_start_page = start // smaller + 1
        sub_end_page = math.ceil(end / smaller)
        print(
            f"{label}: pagina {page} fallo con limit={limit}; "
            f"reintentando paginas {sub_start_page}-{sub_end_page} con limit={smaller}..."
        )

        combined_rows: list[dict[str, Any]] = []
        for sub_page in range(sub_start_page, sub_end_page + 1):
            sub_rows, _, _ = _fetch_page_range(
                path,
                base_params=base_params,
                page=sub_page,
                limit=smaller,
                label=label,
            )
            combined_rows.extend(sub_rows)
        return combined_rows, {}, False


def fetch_all_pages(
    path: str,
    *,
    base_params: dict[str, Any],
    limit: int = DEFAULT_PAGE_LIMIT,
    label: str = "Primus",
) -> list[dict[str, Any]]:
    """Recorre todas las paginas (``page`` / ``limit``) hasta agotar resultados."""
    all_rows: list[dict[str, Any]] = []
    page = 1
    total_pages: int | None = None

    while True:
        print(f"{label}: pagina {page}" + (f"/{total_pages}" if total_pages else "") + "...")
        rows, paging, direct = _fetch_page_range(
            path,
            base_params=base_params,
            page=page,
            limit=limit,
            label=label,
        )
        all_rows.extend(rows)

        if direct:
            pages_raw = paging.get("pages")
            current_raw = paging.get("currentPage", page)
            try:
                total_pages = int(pages_raw) if pages_raw is not None else total_pages
                current_page = int(current_raw)
            except (TypeError, ValueError):
                current_page = page
        else:
            current_page = page

        if not rows:
            break
        if total_pages is not None and current_page >= total_pages:
            break
        if total_pages is None and len(rows) < limit:
            break
        page = current_page + 1
        if page > 10_000:
            raise RuntimeError(f"{label}: demasiadas paginas (>10000); abortando.")

    print(f"{label}: total filas={len(all_rows)}")
    return all_rows

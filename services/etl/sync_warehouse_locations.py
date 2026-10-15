"""Manual Mintsoft location catalog for warehouse 3.

This pipeline is not registered with the scheduler. Refresh it from the Storage page.
"""

from __future__ import annotations

from typing import Any

from services.api.warehouse_locations import WAREHOUSE_ID, fetch_warehouse_locations
from services.warehouse_location_store import replace_warehouse_locations


def run_sync(*, warehouse_id: int = WAREHOUSE_ID) -> dict[str, Any]:
    rows = fetch_warehouse_locations(warehouse_id)
    return replace_warehouse_locations(rows, warehouse_id=warehouse_id)


if __name__ == "__main__":
    result = run_sync()
    print(
        "OK warehouse_location: "
        f"warehouse={result['warehouseId']} "
        f"locations={result['locationCount']} "
        f"rack_locations={result['rackLocationCount']} "
        f"aisles={len(result['aisles'])}",
        flush=True,
    )

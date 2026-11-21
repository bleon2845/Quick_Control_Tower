"""Send the Warehouse hourly status email after each Mintsoft orders sync.

Scheduler: subprocess at :20 and :45 UTC, Monday–Friday, between 11 and 23 h (06:20–18:45 Colombia).
It sends only when there is a successful ``mintsoft_orders_new`` sync today that no email
has covered yet, so each cut goes out once and a late sync is caught at :45.

Manual use (repo root):
    python -m services.etl.send_warehouse_hourly_email --to someone@quick.us
    python -m services.etl.send_warehouse_hourly_email --sample --to someone@quick.us
    python -m services.etl.send_warehouse_hourly_email --sample --preview out/
"""

from __future__ import annotations

import argparse
import logging
import os
import sys
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

_ROOT = Path(__file__).resolve().parents[2]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from services.etl.sync_run_log import (  # noqa: E402
    PIPELINE_MINTSOFT_ORDERS_NEW,
    PIPELINE_WAREHOUSE_HOURLY_EMAIL,
    begin_etl_sync,
    fetch_recent_runs,
    finish_etl_sync,
)

logger = logging.getLogger("qct.etl.warehouse_hourly_email")

EMAIL_TIMEOUT_S = 5 * 60


def _as_utc(value: object) -> datetime | None:
    if not isinstance(value, datetime):
        return None
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def email_needed(
    *,
    latest_sync: dict | None,
    latest_email: dict | None,
    enabled: bool,
    recipients: list[str],
    now: datetime | None = None,
) -> tuple[bool, str]:
    """Pure decision so it can be tested without a database."""
    from services.etl.sync_outbound_dashboard_snapshots import colombia_day_bounds_utc

    if not enabled:
        return False, "disabled"
    if not recipients:
        return False, "no_recipients"
    synced = _as_utc((latest_sync or {}).get("finished_at"))
    if synced is None:
        return False, "no_orders_sync"
    start, end = colombia_day_bounds_utc(now)
    if not start <= synced < end:
        return False, "no_orders_sync_today"
    sent = _as_utc((latest_email or {}).get("finished_at"))
    if sent is not None and sent >= synced:
        return False, "cut_already_sent"
    return True, "new_cut"


def warehouse_email_needed(now: datetime | None = None) -> tuple[bool, str]:
    from services.operational_overview_email import configured_recipients, email_enabled

    latest_sync = fetch_recent_runs(limit=1, pipeline=PIPELINE_MINTSOFT_ORDERS_NEW, status="success")
    latest_email = fetch_recent_runs(limit=1, pipeline=PIPELINE_WAREHOUSE_HOURLY_EMAIL, status="success")
    return email_needed(
        latest_sync=latest_sync[0] if latest_sync else None,
        latest_email=latest_email[0] if latest_email else None,
        enabled=email_enabled(),
        recipients=configured_recipients(),
        now=now,
    )


def run_sync(
    *,
    triggered_by: str = "manual",
    recipients: list[str] | None = None,
    client: str | None = None,
    sample: bool = False,
) -> int:
    """Build and send one email. Returns the number of recipients."""
    from services.auth_email import send_email_message
    from services.operational_overview_email import (
        build_report,
        compose_message,
        configured_client,
        configured_recipients,
        sample_inputs,
    )
    from services.operational_overview_hourly import load_hourly_inputs

    targets = recipients or configured_recipients()
    if not targets:
        raise RuntimeError("Set QCT_WAREHOUSE_EMAIL_TO or pass --to")

    if sample:
        report = build_report(sample_inputs(), sample=True)
        send_email_message(compose_message(report, targets))
        logger.info("Sample warehouse email sent to %s recipient(s)", len(targets))
        return len(targets)

    batch_id = uuid4()
    begin_etl_sync(PIPELINE_WAREHOUSE_HOURLY_EMAIL, triggered_by=triggered_by, batch_id=batch_id)
    try:
        inputs = load_hourly_inputs(client=client or configured_client())
        report = build_report(inputs)
        send_email_message(compose_message(report, targets))
        finish_etl_sync(
            PIPELINE_WAREHOUSE_HOURLY_EMAIL,
            status="success",
            rows_upserted=len(targets),
            triggered_by=triggered_by,
            batch_id=batch_id,
        )
        logger.info("Warehouse email sent: %s", report["subject"])
        return len(targets)
    except Exception as exc:
        finish_etl_sync(
            PIPELINE_WAREHOUSE_HOURLY_EMAIL,
            status="error",
            error_message=str(exc)[:2000],
            triggered_by=triggered_by,
            batch_id=batch_id,
        )
        raise


def write_preview(out_dir: Path, *, sample: bool, client: str | None = None) -> Path:
    """Save the picture, the HTML (image inline) and the text version. Sends nothing."""
    import base64

    from services.operational_overview_email import build_html, build_report, configured_client, sample_inputs

    if sample:
        report = build_report(sample_inputs(), sample=True)
    else:
        from services.operational_overview_hourly import load_hourly_inputs

        report = build_report(load_hourly_inputs(client=client or configured_client()))
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "warehouse-status.png").write_bytes(report["png"])
    src = "data:image/png;base64," + base64.b64encode(report["png"]).decode()
    html_body = build_html(
        report["view"], report["recommendations"], image_cid=None, sample=report["sample"], image_src=src
    )
    (out_dir / "email.html").write_text(html_body, encoding="utf-8")
    (out_dir / "email.txt").write_text(report["text"], encoding="utf-8")
    return out_dir


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Warehouse hourly status email")
    parser.add_argument("--to", action="append", default=[], help="Recipient (repeat or comma separated)")
    parser.add_argument("--client", default=None, help="Client short name (default QCT_WAREHOUSE_EMAIL_CLIENT)")
    parser.add_argument("--sample", action="store_true", help="Use sample data instead of the database")
    parser.add_argument("--preview", metavar="DIR", help="Write PNG/HTML/TXT to DIR and send nothing")
    parser.add_argument("--scheduled", action="store_true", help="Send only if there is a new sync cut")
    args = parser.parse_args(argv)

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

    if args.preview:
        path = write_preview(Path(args.preview), sample=args.sample, client=args.client)
        print(f"Preview written to {path.resolve()}", flush=True)
        return 0

    triggered_by = os.environ.get("ETL_TRIGGERED_BY", "manual").strip() or "manual"
    if args.scheduled:
        should_send, reason = warehouse_email_needed()
        if not should_send:
            print(f"Warehouse email skipped: {reason}", flush=True)
            return 0

    from services.operational_overview_email import parse_recipients

    recipients = parse_recipients(",".join(args.to)) or None
    count = run_sync(triggered_by=triggered_by, recipients=recipients, client=args.client, sample=args.sample)
    print(f"OK warehouse_hourly_email: {count} recipient(s)", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

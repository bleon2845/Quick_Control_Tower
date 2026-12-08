"""Esquema yms, catálogo de features y repositorio (solo test-db)."""

from __future__ import annotations

from datetime import datetime, time, timedelta, timezone
from pathlib import Path

import pytest
from sqlalchemy import text
from sqlalchemy.engine import Engine
from sqlalchemy.exc import DBAPIError, IntegrityError

from qct.core.db.schema_guard import reset_schema_guard_cache
from qct.core.db.unit_of_work import SqlUnitOfWork
from qct.modules.yms.domain.appointment import (
    Appointment,
    AppointmentReference,
    AppointmentSource,
    ReferenceType,
)
from qct.modules.yms.domain.dock import Direction
from qct.modules.yms.domain.errors import (
    AppointmentNotFound,
    DockNotAvailable,
    VersionConflict,
)
from qct.modules.yms.domain.history import ActorKind, StatusChange
from qct.modules.yms.domain.slot import Slot
from qct.modules.yms.domain.status import AppointmentAction, AppointmentStatus
from qct.modules.yms.infrastructure.read_models.appointment_read_model import (
    SqlAppointmentReadModel,
)
from qct.modules.yms.infrastructure.repositories.appointment_repository import (
    SqlAppointmentRepository,
)
from qct.modules.yms.infrastructure.schema_requirements import require_yms_relations
from tests.integration.db import execute_sql_file

_ROOT = Path(__file__).resolve().parents[2]
_SCRIPTS = _ROOT / "scripts"

pytestmark = pytest.mark.integration

_AT = datetime(2026, 12, 3, 18, 0, tzinfo=timezone.utc)


def _apply(engine: Engine, names: tuple[str, ...]) -> None:
    for name in names:
        execute_sql_file(engine, _SCRIPTS / name)


def _bootstrap_catalog(engine: Engine) -> None:
    _apply(
        engine,
        (
            "042_app_auth.sql",
            "071_app_user_features.sql",
            "133_yms_schema.sql",
            "134_yms_feature_catalog.sql",
            "135_yms_dock_kind_and_closures.sql",
            "137_yms_configure_href.sql",
            "138_yms_config_audit.sql",
            "139_yms_deactivate_create_confirmed.sql",
            "140_yms_site_duration_and_cargo.sql",
            "142_yms_split_approve_reject_and_driver.sql",
        ),
    )


def _seed_site_client(engine: Engine) -> tuple[int, int, int, int]:
    with engine.begin() as conn:
        site_id = conn.execute(
            text(
                """
                INSERT INTO yms.site (code, name, mode)
                VALUES ('MIA-FF', 'Miami Fulfillment', 'mintsoft_wms')
                RETURNING id
                """
            )
        ).scalar_one()
        dock_id = conn.execute(
            text(
                """
                INSERT INTO yms.dock (site_id, code, name, direction, sort_order)
                VALUES (:site_id, 'D-01', 'Dock 1', 'inbound', 1)
                RETURNING id
                """
            ),
            {"site_id": site_id},
        ).scalar_one()
        dock_b = conn.execute(
            text(
                """
                INSERT INTO yms.dock (site_id, code, name, direction, sort_order)
                VALUES (:site_id, 'D-02', 'Dock 2', 'inbound', 2)
                RETURNING id
                """
            ),
            {"site_id": site_id},
        ).scalar_one()
        conn.execute(
            text(
                """
                INSERT INTO yms.operating_window (site_id, weekday, opens_at, closes_at)
                VALUES (:site_id, 3, :opens, :closes)
                """
            ),
            {"site_id": site_id, "opens": time(6, 0), "closes": time(18, 0)},
        )
        client_a = conn.execute(
            text(
                """
                INSERT INTO yms.client (shortname, name)
                VALUES ('LANDERS', 'Landers')
                RETURNING id
                """
            )
        ).scalar_one()
        client_b = conn.execute(
            text(
                """
                INSERT INTO yms.client (shortname, name)
                VALUES ('INCAMETAL', 'Incametal')
                RETURNING id
                """
            )
        ).scalar_one()
    return int(site_id), int(dock_id), int(client_a), int(client_b)


def _slot(start: datetime | None = None, minutes: int = 60) -> Slot:
    begin = start or _AT
    return Slot(start_utc=begin, end_utc=begin + timedelta(minutes=minutes))


def _confirm_via_request(
    *,
    number: str,
    site_id: int,
    client_id: int,
    slot: Slot,
    dock_id: int,
    references: tuple[AppointmentReference, ...] = (
        AppointmentReference(ReferenceType.ASN, "26000038"),
    ),
) -> tuple[Appointment, StatusChange]:
    """Cita confirmada para fixtures: request + confirm; el log inicial es CREATE."""
    requested, _ = Appointment.request(
        number=number,
        site_id=site_id,
        client_id=client_id,
        slot=slot,
        references=references,
        notify_emails=("ops@example.com",),
        source=AppointmentSource.MANUAL,
        suggested_dock_id=dock_id,
        at=_AT,
        actor_kind=ActorKind.USER,
        actor_ref="user:1",
    )
    confirmed, _ = requested.confirm(
        suggested_dock_id=dock_id,
        at=_AT,
        actor_kind=ActorKind.USER,
        actor_ref="user:1",
    )
    return confirmed, StatusChange(
        from_status=None,
        to_status=AppointmentStatus.CONFIRMED,
        action=AppointmentAction.CREATE,
        reason_code=None,
        comment="confirmed fixture",
        occurred_at=_AT,
        actor_kind=ActorKind.USER,
        actor_ref="user:1",
        is_revert=False,
    )


def _make_confirmed(
    *,
    number: str,
    site_id: int,
    client_id: int,
    dock_id: int,
    slot: Slot | None = None,
) -> tuple[Appointment, StatusChange]:
    return _confirm_via_request(
        number=number,
        site_id=site_id,
        client_id=client_id,
        slot=slot or _slot(),
        dock_id=dock_id,
    )


def test_133_and_134_apply_twice(fresh_db: Engine) -> None:
    _bootstrap_catalog(fresh_db)
    _apply(
        fresh_db,
        (
            "133_yms_schema.sql",
            "134_yms_feature_catalog.sql",
            "135_yms_dock_kind_and_closures.sql",
            "137_yms_configure_href.sql",
            "138_yms_config_audit.sql",
        ),
    )
    reset_schema_guard_cache()
    require_yms_relations(fresh_db)
    with fresh_db.connect() as conn:
        assert conn.execute(text("SELECT to_regclass('yms.appointment')")).scalar_one()
        n = conn.execute(
            text("SELECT count(*) FROM app_feature_catalog WHERE page_key = 'yms'")
        ).scalar_one()
        assert n == 17


def test_checks_and_immutability(fresh_db: Engine) -> None:
    _bootstrap_catalog(fresh_db)
    site_id, dock_id, client_id, _ = _seed_site_client(fresh_db)

    with fresh_db.begin() as conn:
        with pytest.raises(IntegrityError):
            conn.execute(
                text(
                    """
                    INSERT INTO yms.appointment (
                        number, site_id, client_id, direction, status,
                        start_at, end_at, source, version, last_event_at
                    ) VALUES (
                        'APT-26-00001', :site_id, :client_id, 'inbound', 'bogus',
                        :start_at, :end_at, 'manual', 1, :start_at
                    )
                    """
                ),
                {
                    "site_id": site_id,
                    "client_id": client_id,
                    "start_at": _AT,
                    "end_at": _AT + timedelta(hours=1),
                },
            )

    with fresh_db.begin() as conn:
        with pytest.raises(IntegrityError):
            conn.execute(
                text(
                    """
                    INSERT INTO yms.appointment (
                        number, site_id, client_id, direction, status,
                        start_at, end_at, source, version, last_event_at
                    ) VALUES (
                        'BAD-NUMBER', :site_id, :client_id, 'inbound', 'confirmed',
                        :start_at, :end_at, 'manual', 1, :start_at
                    )
                    """
                ),
                {
                    "site_id": site_id,
                    "client_id": client_id,
                    "start_at": _AT,
                    "end_at": _AT + timedelta(hours=1),
                },
            )

    with fresh_db.begin() as conn:
        with pytest.raises(IntegrityError):
            conn.execute(
                text(
                    """
                    INSERT INTO yms.appointment (
                        number, site_id, client_id, direction, status,
                        start_at, end_at, source, version, last_event_at
                    ) VALUES (
                        'APT-26-00001', :site_id, :client_id, 'inbound', 'confirmed',
                        :start_at, :end_at, 'manual', 1, :start_at
                    )
                    """
                ),
                {
                    "site_id": site_id,
                    "client_id": client_id,
                    "start_at": _AT,
                    "end_at": _AT + timedelta(minutes=20),
                },
            )

    with fresh_db.begin() as conn:
        with pytest.raises(IntegrityError):
            conn.execute(
                text(
                    """
                    INSERT INTO yms.client_contact (client_id, email)
                    VALUES (:client_id, 'Ops@Example.COM')
                    """
                ),
                {"client_id": client_id},
            )

    with fresh_db.begin() as conn:
        appt_id = conn.execute(
            text(
                """
                INSERT INTO yms.appointment (
                    number, site_id, client_id, direction, status,
                    start_at, end_at, source, version, last_event_at
                ) VALUES (
                    'APT-26-00001', :site_id, :client_id, 'inbound', 'confirmed',
                    :start_at, :end_at, 'manual', 1, :start_at
                )
                RETURNING id
                """
            ),
            {
                "site_id": site_id,
                "client_id": client_id,
                "start_at": _AT,
                "end_at": _AT + timedelta(hours=1),
            },
        ).scalar_one()
        log_id = conn.execute(
            text(
                """
                INSERT INTO yms.appointment_status_log (
                    appointment_id, from_status, to_status, action,
                    occurred_at, actor_kind, is_revert
                ) VALUES (
                    :appointment_id, NULL, 'confirmed', 'create',
                    :occurred_at, 'user', FALSE
                )
                RETURNING id
                """
            ),
            {"appointment_id": appt_id, "occurred_at": _AT},
        ).scalar_one()
        sched_id = conn.execute(
            text(
                """
                INSERT INTO yms.appointment_schedule_change (
                    appointment_id, previous_start, previous_end, new_start, new_end,
                    reason_code, occurred_at, actor_kind
                ) VALUES (
                    :appointment_id, :start_at, :end_at, :start_at, :end_at,
                    'other', :occurred_at, 'user'
                )
                RETURNING id
                """
            ),
            {
                "appointment_id": appt_id,
                "start_at": _AT,
                "end_at": _AT + timedelta(hours=1),
                "occurred_at": _AT,
            },
        ).scalar_one()

    with fresh_db.begin() as conn:
        with pytest.raises(DBAPIError):
            conn.execute(
                text("UPDATE yms.appointment_status_log SET comment = 'x' WHERE id = :id"),
                {"id": log_id},
            )
    with fresh_db.begin() as conn:
        with pytest.raises(DBAPIError):
            conn.execute(
                text("DELETE FROM yms.appointment_status_log WHERE id = :id"),
                {"id": log_id},
            )
    with fresh_db.begin() as conn:
        with pytest.raises(DBAPIError):
            conn.execute(
                text("UPDATE yms.appointment_schedule_change SET comment = 'x' WHERE id = :id"),
                {"id": sched_id},
            )
    with fresh_db.begin() as conn:
        with pytest.raises(DBAPIError):
            conn.execute(
                text("DELETE FROM yms.appointment_schedule_change WHERE id = :id"),
                {"id": sched_id},
            )
    with fresh_db.begin() as conn:
        with pytest.raises(IntegrityError):
            conn.execute(
                text("DELETE FROM yms.appointment WHERE id = :id"),
                {"id": appt_id},
            )

    with fresh_db.begin() as conn:
        with pytest.raises(IntegrityError):
            conn.execute(
                text(
                    """
                    INSERT INTO yms.appointment_status_log (
                        appointment_id, from_status, to_status, action, reason_code,
                        occurred_at, actor_kind, is_revert
                    ) VALUES (
                        :appointment_id, 'confirmed', 'rejected', 'confirm', 'other',
                        :occurred_at, 'user', FALSE
                    )
                    """
                ),
                {"appointment_id": appt_id, "occurred_at": _AT + timedelta(minutes=1)},
            )


def test_134_features_only_catalog(fresh_db: Engine) -> None:
    _bootstrap_catalog(fresh_db)
    with fresh_db.connect() as conn:
        rows = conn.execute(
            text(
                """
                SELECT feature_key, admin_only, allow_write, href
                FROM app_feature_catalog
                WHERE page_key = 'yms'
                ORDER BY sort_order
                """
            )
        ).all()
        assert len(rows) == 17
        assert all(row.admin_only is False for row in rows)
        assert rows[0].feature_key == "view_board"
        assert rows[0].allow_write is False
        assert rows[0].href == "/platform/warehouse/yms"
        assert rows[1].feature_key == "create_request"
        assert rows[1].href == "/platform/warehouse/yms/new"
        access = conn.execute(text("SELECT count(*) FROM app_user_feature_access")).scalar_one()
        assert access == 0


def test_repository_add_get_number_save_booked(fresh_db: Engine) -> None:
    _bootstrap_catalog(fresh_db)
    site_id, dock_id, client_id, _ = _seed_site_client(fresh_db)
    uow = SqlUnitOfWork(engine=fresh_db)
    with uow as tx:
        repo = SqlAppointmentRepository(tx)
        assert repo.next_number(2026) == "APT-26-00001"
        assert repo.next_number(2026) == "APT-26-00002"
        assert repo.next_number(2027) == "APT-27-00001"

        appt, change = _make_confirmed(
            number="APT-26-00010",
            site_id=site_id,
            client_id=client_id,
            dock_id=dock_id,
        )
        appt_id = repo.add(appt, change)
        assert appt_id > 0
        loaded, history = repo.get("APT-26-00010")
        assert loaded.number == "APT-26-00010"
        assert loaded.notify_emails == ("ops@example.com",)
        assert len(loaded.references) == 1
        assert history[0].action is AppointmentAction.CREATE

        expected = loaded.version
        updated, status_change, schedule = loaded.reschedule(
            new_slot=_slot(_AT + timedelta(hours=2)),
            reason_code="carrier_delay",
            comment="moved",
            at=_AT + timedelta(minutes=5),
            actor_kind=ActorKind.USER,
            actor_ref="user:1",
            suggested_dock_id=dock_id,
        )
        repo.save(
            updated,
            expected_version=expected,
            change=status_change,
            schedule_change=schedule,
        )
        again, _ = repo.get("APT-26-00010")
        assert again.reschedule_count == 1

        with pytest.raises(VersionConflict):
            repo.save(
                again,
                expected_version=expected,
                change=status_change,
            )

        # Cancelled / deleted / requested without dock are ignored by booked_slots.
        # Una solicitud con muelle ocupa el muelle.
        cancelled, cancel_change = again.cancel(
            reason_code="other",
            comment=None,
            at=_AT + timedelta(minutes=10),
            actor_kind=ActorKind.USER,
            actor_ref="user:1",
        )
        repo.save(cancelled, expected_version=again.version, change=cancel_change)

        req, req_change = Appointment.request(
            number="APT-26-00011",
            site_id=site_id,
            client_id=client_id,
            slot=_slot(_AT + timedelta(hours=4)),
            references=(AppointmentReference(ReferenceType.ASN, "26000011"),),
            suggested_dock_id=dock_id,
            at=_AT + timedelta(minutes=11),
            actor_kind=ActorKind.USER,
            actor_ref="user:1",
        )
        repo.add(req, req_change)

        orphan, orphan_change = Appointment.request(
            number="APT-26-00014",
            site_id=site_id,
            client_id=client_id,
            slot=_slot(_AT + timedelta(hours=5)),
            references=(AppointmentReference(ReferenceType.ASN, "26000014"),),
            suggested_dock_id=dock_id,
            at=_AT + timedelta(minutes=12),
            actor_kind=ActorKind.USER,
            actor_ref="user:1",
        )
        orphan_id = repo.add(orphan, orphan_change)
        tx.connection.execute(
            text(
                "UPDATE yms.appointment SET suggested_dock_id = NULL WHERE id = :id"
            ),
            {"id": orphan_id},
        )

        other, other_change = _make_confirmed(
            number="APT-26-00012",
            site_id=site_id,
            client_id=client_id,
            dock_id=dock_id,
            slot=_slot(_AT + timedelta(hours=6)),
        )
        other_id = repo.add(other, other_change)
        tx.connection.execute(
            text("UPDATE yms.appointment SET deleted_at = now() WHERE id = :id"),
            {"id": other_id},
        )

        active, active_change = _make_confirmed(
            number="APT-26-00013",
            site_id=site_id,
            client_id=client_id,
            dock_id=dock_id,
            slot=_slot(_AT + timedelta(hours=8)),
        )
        repo.add(active, active_change)

        booked = repo.booked_slots(
            dock_id, _slot(_AT, minutes=24 * 60)
        )
        numbers = {item.appointment_number for item in booked}
        assert "APT-26-00013" in numbers
        assert "APT-26-00011" in numbers  # requested with suggested dock
        assert "APT-26-00010" not in numbers  # cancelled
        assert "APT-26-00014" not in numbers  # requested without dock (legacy)
        assert "APT-26-00012" not in numbers  # soft-deleted


def test_booked_slots_for_docks_matches_per_dock(fresh_db: Engine) -> None:
    _bootstrap_catalog(fresh_db)
    site_id, dock_a, client_id, _ = _seed_site_client(fresh_db)
    with fresh_db.connect() as conn:
        dock_b = int(
            conn.execute(
                text(
                    """
                    SELECT id FROM yms.dock
                    WHERE site_id = :site_id AND code = 'D-02'
                    """
                ),
                {"site_id": site_id},
            ).scalar_one()
        )

    uow = SqlUnitOfWork(engine=fresh_db)
    with uow as tx:
        repo = SqlAppointmentRepository(tx)
        first, change_a = _make_confirmed(
            number="APT-26-02001",
            site_id=site_id,
            client_id=client_id,
            dock_id=dock_a,
            slot=_slot(_AT),
        )
        second, change_b = _make_confirmed(
            number="APT-26-02002",
            site_id=site_id,
            client_id=client_id,
            dock_id=dock_b,
            slot=_slot(_AT + timedelta(hours=2)),
        )
        repo.add(first, change_a)
        repo.add(second, change_b)

        window = _slot(_AT, minutes=24 * 60)
        per_dock = repo.booked_slots(dock_a, window) + repo.booked_slots(dock_b, window)
        batched = repo.booked_slots_for_docks((dock_a, dock_b), window)
        assert {(item.appointment_number, item.dock_id) for item in batched} == {
            (item.appointment_number, item.dock_id) for item in per_dock
        }
        assert {item.appointment_number for item in batched} == {
            "APT-26-02001",
            "APT-26-02002",
        }


def test_lock_dock_blocks_second_connection(fresh_db: Engine) -> None:
    from types import SimpleNamespace

    from sqlalchemy import create_engine
    from sqlalchemy.pool import NullPool

    _bootstrap_catalog(fresh_db)
    site_id, dock_id, _, _ = _seed_site_client(fresh_db)

    # El fixture usa pool_size=1; hace falta un engine por conexión.
    # Pasar el URL object (no str) para no perder la contraseña enmascarada.
    engine_a = create_engine(fresh_db.url, poolclass=NullPool)
    engine_b = create_engine(fresh_db.url, poolclass=NullPool)
    try:
        with engine_a.connect() as conn_a:
            tx_a = conn_a.begin()
            try:
                repo_a = SqlAppointmentRepository(SimpleNamespace(connection=conn_a))  # type: ignore[arg-type]
                locked = repo_a.lock_dock(site_id, dock_id)
                assert locked.id == dock_id

                with engine_b.connect() as conn_b:
                    tx_b = conn_b.begin()
                    try:
                        conn_b.execute(text("SET LOCAL lock_timeout = '1s'"))
                        repo_b = SqlAppointmentRepository(
                            SimpleNamespace(connection=conn_b)  # type: ignore[arg-type]
                        )
                        with pytest.raises(DBAPIError):
                            repo_b.lock_dock(site_id, dock_id)
                    finally:
                        tx_b.rollback()
            finally:
                tx_a.rollback()

        with SqlUnitOfWork(engine=fresh_db) as tx:
            repo = SqlAppointmentRepository(tx)
            dock = repo.lock_dock(site_id, dock_id)
            assert dock.id == dock_id
            with pytest.raises(DockNotAvailable):
                repo.lock_dock(site_id, 999999)
    finally:
        engine_a.dispose()
        engine_b.dispose()


def test_read_models_filter_by_client(fresh_db: Engine) -> None:
    _bootstrap_catalog(fresh_db)
    site_id, dock_id, client_a, client_b = _seed_site_client(fresh_db)
    with SqlUnitOfWork(engine=fresh_db) as tx:
        repo = SqlAppointmentRepository(tx)
        a, ca = _make_confirmed(
            number="APT-26-00020",
            site_id=site_id,
            client_id=client_a,
            dock_id=dock_id,
        )
        b, cb = _make_confirmed(
            number="APT-26-00021",
            site_id=site_id,
            client_id=client_b,
            dock_id=dock_id,
            slot=_slot(_AT + timedelta(hours=2)),
        )
        repo.add(a, ca)
        repo.add(b, cb)

        reads = SqlAppointmentReadModel(tx)
        board_a = reads.board(
            site_id, _AT - timedelta(hours=1), _AT + timedelta(days=1), client_a
        )
        assert {row.number for row in board_a} == {"APT-26-00020"}
        assert reads.detail("APT-26-00021", client_a) is None
        detail_b = reads.detail("APT-26-00021", client_b)
        assert detail_b is not None
        assert detail_b.number == "APT-26-00021"


def test_composite_dock_fk_and_start_alignment(fresh_db: Engine) -> None:
    _bootstrap_catalog(fresh_db)
    site_id, _dock_id, client_id, _ = _seed_site_client(fresh_db)
    with fresh_db.begin() as conn:
        other_site = conn.execute(
            text(
                """
                INSERT INTO yms.site (code, name, mode)
                VALUES ('MIA-XD', 'Miami Crossdock', 'crossdock')
                RETURNING id
                """
            )
        ).scalar_one()
        foreign_dock = conn.execute(
            text(
                """
                INSERT INTO yms.dock (site_id, code, name, direction, sort_order)
                VALUES (:site_id, 'X-01', 'Foreign', 'inbound', 1)
                RETURNING id
                """
            ),
            {"site_id": other_site},
        ).scalar_one()

    misaligned = datetime(2026, 12, 3, 15, 7, tzinfo=timezone.utc)
    with fresh_db.begin() as conn:
        with pytest.raises(IntegrityError):
            conn.execute(
                text(
                    """
                    INSERT INTO yms.appointment (
                        number, site_id, client_id, direction, status,
                        start_at, end_at, suggested_dock_id, source, version, last_event_at
                    ) VALUES (
                        'APT-26-00030', :site_id, :client_id, 'inbound', 'confirmed',
                        :start_at, :end_at, :dock_id, 'manual', 1, :start_at
                    )
                    """
                ),
                {
                    "site_id": site_id,
                    "client_id": client_id,
                    "dock_id": foreign_dock,
                    "start_at": _AT,
                    "end_at": _AT + timedelta(hours=1),
                },
            )

    with fresh_db.begin() as conn:
        with pytest.raises(IntegrityError):
            conn.execute(
                text(
                    """
                    INSERT INTO yms.appointment (
                        number, site_id, client_id, direction, status,
                        start_at, end_at, dock_id, source, version, last_event_at
                    ) VALUES (
                        'APT-26-00031', :site_id, :client_id, 'inbound', 'confirmed',
                        :start_at, :end_at, :dock_id, 'manual', 1, :start_at
                    )
                    """
                ),
                {
                    "site_id": site_id,
                    "client_id": client_id,
                    "dock_id": foreign_dock,
                    "start_at": _AT,
                    "end_at": _AT + timedelta(hours=1),
                },
            )

    with fresh_db.begin() as conn:
        with pytest.raises(IntegrityError):
            conn.execute(
                text(
                    """
                    INSERT INTO yms.appointment (
                        number, site_id, client_id, direction, status,
                        start_at, end_at, source, version, last_event_at
                    ) VALUES (
                        'APT-26-00032', :site_id, :client_id, 'inbound', 'confirmed',
                        :start_at, :end_at, 'manual', 1, :start_at
                    )
                    """
                ),
                {
                    "site_id": site_id,
                    "client_id": client_id,
                    "start_at": misaligned,
                    "end_at": misaligned + timedelta(minutes=15),
                },
            )


def test_audit_fields_not_found_and_board_refs(fresh_db: Engine) -> None:
    _bootstrap_catalog(fresh_db)
    site_id, dock_id, client_id, _ = _seed_site_client(fresh_db)
    with SqlUnitOfWork(engine=fresh_db) as tx:
        repo = SqlAppointmentRepository(tx)
        with pytest.raises(AppointmentNotFound):
            repo.get("APT-26-99999")

        appt, change = _make_confirmed(
            number="APT-26-00040",
            site_id=site_id,
            client_id=client_id,
            dock_id=dock_id,
        )
        assert change.actor_ref == "user:1"
        repo.add(appt, change)
        row = tx.connection.execute(
            text(
                """
                SELECT created_by, updated_by FROM yms.appointment
                WHERE number = 'APT-26-00040'
                """
            )
        ).one()
        assert row.created_by == "user:1"
        assert row.updated_by == "user:1"

        loaded, _ = repo.get("APT-26-00040")
        updated, status_change, schedule = loaded.reschedule(
            new_slot=_slot(_AT + timedelta(hours=2)),
            reason_code="carrier_delay",
            comment="audit",
            at=_AT + timedelta(minutes=5),
            actor_kind=ActorKind.USER,
            actor_ref="user:99",
            suggested_dock_id=dock_id,
        )
        repo.save(
            updated,
            expected_version=loaded.version,
            change=status_change,
            schedule_change=schedule,
        )
        row2 = tx.connection.execute(
            text(
                """
                SELECT created_by, updated_by FROM yms.appointment
                WHERE number = 'APT-26-00040'
                """
            )
        ).one()
        assert row2.created_by == "user:1"
        assert row2.updated_by == "user:99"

        specs = (
            ("APT-26-00041", "ASN-A", _AT + timedelta(hours=3)),
            ("APT-26-00042", "ASN-B", _AT + timedelta(hours=4)),
            ("APT-26-00043", "ASN-C", _AT + timedelta(hours=5)),
        )
        for number, asn, start in specs:
            item, ch = _confirm_via_request(
                number=number,
                site_id=site_id,
                client_id=client_id,
                slot=_slot(start),
                dock_id=dock_id,
                references=(AppointmentReference(ReferenceType.ASN, asn),),
            )
            repo.add(item, ch)

        tx.connection.execute(
            text(
                """
                UPDATE yms.appointment
                SET plate = 'LOS789', vehicle_type = 'sprinter_van'
                WHERE number = 'APT-26-00041'
                """
            )
        )
        reads = SqlAppointmentReadModel(tx)
        board = reads.board(
            site_id, _AT + timedelta(hours=3), _AT + timedelta(hours=6), None
        )
        by_number = {row.number: row for row in board}
        assert set(by_number) == {"APT-26-00041", "APT-26-00042", "APT-26-00043"}
        assert by_number["APT-26-00041"].references[0].ref_value == "ASN-A"
        assert by_number["APT-26-00042"].references[0].ref_value == "ASN-B"
        assert by_number["APT-26-00043"].references[0].ref_value == "ASN-C"
        assert by_number["APT-26-00041"].plate == "LOS789"
        assert by_number["APT-26-00041"].vehicle_type == "sprinter_van"
        assert by_number["APT-26-00042"].plate is None
        assert by_number["APT-26-00042"].vehicle_type is None


def test_135_136_miami_fulfillment_seed(fresh_db: Engine) -> None:
    """Aplica 133–136 con finance_holidays y mintsoft_client mínimas; 136 es idempotente."""
    with fresh_db.begin() as conn:
        conn.execute(
            text(
                """
                CREATE TABLE public.finance_holidays (
                    holiday_date DATE PRIMARY KEY,
                    description TEXT
                )
                """
            )
        )
        conn.execute(
            text(
                """
                INSERT INTO public.finance_holidays (holiday_date, description)
                VALUES
                    (CURRENT_DATE + 10, 'Future Holiday'),
                    (CURRENT_DATE - 30, 'Past Holiday')
                """
            )
        )
        conn.execute(
            text(
                """
                CREATE TABLE public.mintsoft_client (
                    mintsoft_id BIGINT PRIMARY KEY,
                    short_name TEXT,
                    name TEXT,
                    active TEXT
                )
                """
            )
        )
        conn.execute(
            text(
                """
                INSERT INTO public.mintsoft_client (mintsoft_id, short_name, name, active)
                VALUES
                    (101, 'LANDERS', 'Landers Co', 'Y'),
                    (102, '  ', 'Blank Short', 'Y'),
                    (103, 'INACTIVE', 'Inactive Co', 'N')
                """
            )
        )

    _bootstrap_catalog(fresh_db)
    _apply(fresh_db, ("136_yms_seed_miami_fulfillment.sql",))
    _apply(fresh_db, ("136_yms_seed_miami_fulfillment.sql",))
    reset_schema_guard_cache()
    require_yms_relations(fresh_db)

    with fresh_db.connect() as conn:
        site = conn.execute(
            text(
                """
                SELECT id, code, name, timezone, mode
                FROM yms.site WHERE code = 'MIA-FUL'
                """
            )
        ).one()
        assert site.name == "Miami Fulfillment"
        assert site.timezone == "America/New_York"
        assert site.mode == "mintsoft_wms"

        docks = conn.execute(
            text(
                """
                SELECT code, kind, sort_order
                FROM yms.dock
                WHERE site_id = :site_id
                ORDER BY sort_order, code
                """
            ),
            {"site_id": site.id},
        ).all()
        assert len(docks) == 16
        assert [row.code for row in docks[:15]] == [f"D-{i:02d}" for i in range(1, 16)]
        assert all(row.kind == "dock" for row in docks[:15])
        assert docks[-1].code == "RAMP-01"
        assert docks[-1].kind == "ramp"
        assert docks[-1].sort_order == 160

        windows = conn.execute(
            text(
                """
                SELECT weekday, opens_at, closes_at
                FROM yms.operating_window
                WHERE site_id = :site_id
                ORDER BY weekday
                """
            ),
            {"site_id": site.id},
        ).all()
        assert [row.weekday for row in windows] == [0, 1, 2, 3, 4]
        assert all(str(row.opens_at).startswith("08:00") for row in windows)
        assert all(str(row.closes_at).startswith("15:00") for row in windows)

        closures = conn.execute(
            text(
                """
                SELECT closed_on, reason, source
                FROM yms.site_closure
                WHERE site_id = :site_id
                ORDER BY closed_on
                """
            ),
            {"site_id": site.id},
        ).all()
        assert len(closures) == 1
        assert closures[0].reason == "Future Holiday"
        assert closures[0].source == "us_holiday"

        clients = conn.execute(
            text(
                """
                SELECT shortname, name, mintsoft_client_id
                FROM yms.client
                ORDER BY shortname
                """
            )
        ).all()
        assert len(clients) == 1
        assert clients[0].shortname == "LANDERS"
        assert clients[0].name == "Landers Co"
        assert clients[0].mintsoft_client_id == 101

        assert (
            conn.execute(text("SELECT count(*) FROM yms.site WHERE code = 'MIA-FUL'")).scalar_one()
            == 1
        )
        assert (
            conn.execute(
                text("SELECT count(*) FROM yms.dock WHERE site_id = :site_id"),
                {"site_id": site.id},
            ).scalar_one()
            == 16
        )


def test_139_deactivates_create_confirmed(fresh_db: Engine) -> None:
    _apply(
        fresh_db,
        (
            "042_app_auth.sql",
            "071_app_user_features.sql",
            "134_yms_feature_catalog.sql",
        ),
    )
    with fresh_db.begin() as conn:
        user_id = conn.execute(
            text(
                """
                INSERT INTO app_users (email, password_hash, user_type, is_active)
                VALUES ('yms-f1@example.com', 'x', 'company', TRUE)
                RETURNING id
                """
            )
        ).scalar_one()
        conn.execute(
            text(
                """
                INSERT INTO app_user_feature_access
                    (user_id, page_key, feature_key, can_read, can_write)
                VALUES (:user_id, 'yms', 'create_confirmed', TRUE, TRUE)
                """
            ),
            {"user_id": user_id},
        )
        before = conn.execute(
            text(
                """
                SELECT is_active FROM app_feature_catalog
                WHERE page_key = 'yms' AND feature_key = 'create_confirmed'
                """
            )
        ).scalar_one()
        assert before is True
    _apply(fresh_db, ("139_yms_deactivate_create_confirmed.sql",))
    with fresh_db.connect() as conn:
        active = conn.execute(
            text(
                """
                SELECT is_active FROM app_feature_catalog
                WHERE page_key = 'yms' AND feature_key = 'create_confirmed'
                """
            )
        ).scalar_one()
        assert active is False
        grants = conn.execute(
            text(
                """
                SELECT count(*) FROM app_user_feature_access
                WHERE page_key = 'yms' AND feature_key = 'create_confirmed'
                """
            )
        ).scalar_one()
        assert grants == 0


def test_142_splits_approve_reject_and_update_driver(fresh_db: Engine) -> None:
    _apply(
        fresh_db,
        (
            "042_app_auth.sql",
            "071_app_user_features.sql",
            "134_yms_feature_catalog.sql",
        ),
    )
    with fresh_db.begin() as conn:
        user_id = conn.execute(
            text(
                """
                INSERT INTO app_users (email, password_hash, user_type, is_active)
                VALUES ('yms-f1b@example.com', 'x', 'company', TRUE)
                RETURNING id
                """
            )
        ).scalar_one()
        conn.execute(
            text(
                """
                INSERT INTO app_user_feature_access
                    (user_id, page_key, feature_key, can_read, can_write)
                VALUES
                    (:user_id, 'yms', 'approve_reject', TRUE, TRUE),
                    (:user_id, 'yms', 'modify', TRUE, TRUE)
                """
            ),
            {"user_id": user_id},
        )
    _apply(
        fresh_db,
        (
            "142_yms_split_approve_reject_and_driver.sql",
            "142_yms_split_approve_reject_and_driver.sql",
        ),
    )
    with fresh_db.connect() as conn:
        rows = conn.execute(
            text(
                """
                SELECT feature_key, is_active
                FROM app_feature_catalog
                WHERE page_key = 'yms'
                  AND feature_key IN ('approve', 'reject', 'update_driver', 'approve_reject')
                ORDER BY feature_key
                """
            )
        ).all()
        assert [(row.feature_key, row.is_active) for row in rows] == [
            ("approve", True),
            ("approve_reject", False),
            ("reject", True),
            ("update_driver", True),
        ]
        grants = conn.execute(
            text(
                """
                SELECT feature_key, can_read, can_write
                FROM app_user_feature_access
                WHERE user_id = :user_id AND page_key = 'yms'
                ORDER BY feature_key
                """
            ),
            {"user_id": user_id},
        ).all()
        assert [(row.feature_key, row.can_read, row.can_write) for row in grants] == [
            ("approve", True, True),
            ("modify", True, True),
            ("reject", True, True),
            ("update_driver", True, True),
        ]


def test_140_rejects_booking_references(fresh_db: Engine) -> None:
    _apply(
        fresh_db,
        (
            "042_app_auth.sql",
            "071_app_user_features.sql",
            "133_yms_schema.sql",
            "134_yms_feature_catalog.sql",
            "135_yms_dock_kind_and_closures.sql",
            "138_yms_config_audit.sql",
        ),
    )
    site_id, _dock_id, client_id, _ = _seed_site_client(fresh_db)
    with fresh_db.begin() as conn:
        appt_id = conn.execute(
            text(
                """
                INSERT INTO yms.appointment (
                    number, site_id, client_id, direction, status,
                    start_at, end_at, source, version, last_event_at
                ) VALUES (
                        'APT-26-00901', :site_id, :client_id, 'inbound', 'requested',
                        :start_at, :end_at, 'manual', 1, :start_at
                    )
                    RETURNING id
                    """
                ),
                {
                    "site_id": site_id,
                    "client_id": client_id,
                    "start_at": _AT,
                    "end_at": _AT + timedelta(hours=1),
                },
            ).scalar_one()
        conn.execute(
            text(
                """
                INSERT INTO yms.appointment_reference (appointment_id, ref_type, ref_value)
                VALUES (:appointment_id, 'booking', 'BK-1')
                """
            ),
            {"appointment_id": appt_id},
        )
    with pytest.raises((DBAPIError, IntegrityError)) as excinfo:
        _apply(fresh_db, ("140_yms_site_duration_and_cargo.sql",))
    assert "booking" in str(excinfo.value).lower()


def test_141_seeds_miami_in_out(fresh_db: Engine) -> None:
    _bootstrap_catalog(fresh_db)
    _apply(
        fresh_db,
        (
            "136_yms_seed_miami_fulfillment.sql",
            "141_yms_seed_miami_in_out.sql",
            "141_yms_seed_miami_in_out.sql",
        ),
    )
    with fresh_db.connect() as conn:
        site = conn.execute(
            text(
                """
                SELECT code, name, mode, timezone,
                       min_appointment_minutes, duration_step_minutes
                FROM yms.site WHERE code = 'MIA-IO'
                """
            )
        ).one()
        assert site.name == "Miami In & Out"
        assert site.mode == "crossdock"
        assert site.timezone == "America/New_York"
        assert site.min_appointment_minutes == 30
        assert site.duration_step_minutes == 30
        docks = conn.execute(
            text(
                """
                SELECT d.code, d.kind FROM yms.dock d
                JOIN yms.site s ON s.id = d.site_id
                WHERE s.code = 'MIA-IO'
                ORDER BY d.sort_order
                """
            )
        ).all()
        assert len(docks) == 16
        assert docks[-1].code == "RAMP-01"
        assert docks[-1].kind == "ramp"
        windows = conn.execute(
            text(
                """
                SELECT count(*) FROM yms.operating_window w
                JOIN yms.site s ON s.id = w.site_id
                WHERE s.code = 'MIA-IO'
                """
            )
        ).scalar_one()
        assert windows == 5

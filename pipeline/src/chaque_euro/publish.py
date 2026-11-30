import sqlite3
from datetime import date
from pathlib import Path

from .fetch import FetchRecord

PACKAGING_TABLES = {"source_urls"}


def _read(path: Path) -> sqlite3.Connection:
    return sqlite3.connect(f"{path.resolve().as_uri()}?mode=ro", uri=True)


def _tables(db: sqlite3.Connection) -> set[str]:
    return {
        row[0]
        for row in db.execute("select name from sqlite_master where type='table'")
        if not row[0].startswith(("sqlite_", "_cf_"))
    }


def _count(db: sqlite3.Connection, table: str) -> int:
    quoted = table.replace('"', '""')
    return int(db.execute(f'select count(*) from "{quoted}"').fetchone()[0])


def gate(candidate: Path, published: Path | None) -> bool:
    with _read(candidate) as new:
        if new.execute("pragma quick_check").fetchone()[0] != "ok":
            print("FAIL: candidate SQLite integrity check")
            return False
        tables = _tables(new)
        if not tables:
            print("FAIL: candidate has no data tables")
            return False
        if published is None:
            print(f"PASS: first publication, {len(tables)} tables")
            return True
        passed = True
        with _read(published) as old:
            for table in sorted(_tables(old)):
                before = _count(old, table)
                after = _count(new, table) if table in tables else None
                valid = (
                    after is not None
                    and after > 0
                    and (table in PACKAGING_TABLES or after >= before * 0.8)
                )
                print(f"{'PASS' if valid else 'FAIL'}: {table}: {before} -> {after}")
                passed = passed and valid
        return passed


def prepare_database(candidate: Path, published: Path | None, output: Path) -> None:
    if output.exists():
        raise FileExistsError(output)
    with _read(candidate) as source, sqlite3.connect(output) as destination:
        source.backup(destination)
        if published is not None:
            with _read(published) as current:
                schema = current.execute(
                    "select sql from sqlite_master where name='_cf_METADATA'"
                ).fetchone()
                if schema:
                    destination.execute("drop table if exists _cf_METADATA")
                    destination.execute(schema[0])
                    destination.executemany(
                        "insert into _cf_METADATA values (?, ?)",
                        current.execute("select * from _cf_METADATA"),
                    )
        destination.commit()
        destination.execute("pragma journal_mode=delete")


def update_freshness(database: Path, records: dict[str, FetchRecord]) -> None:
    if not database.is_file():
        raise FileNotFoundError(database)
    with sqlite3.connect(database, timeout=60) as db:
        db.executemany(
            "update sources set checked_at=case when sha256=? then ? else checked_at end, "
            "refresh_error=? where id=? and (sha256=? or ? is not null)",
            [
                (
                    record.sha256,
                    record.checked_at or record.retrieved_at,
                    record.error,
                    source_id,
                    record.sha256,
                    record.error,
                )
                for source_id, record in records.items()
            ],
        )


def _billions(value: float) -> str:
    return f"{value / 1e9:.1f} Md€".replace(".", ",")


def _decreasing_state_months(db: sqlite3.Connection) -> list[str]:
    return [
        f"Budget de l'État : {label} cumulées en baisse en {month:02d}/{year}"
        for year, month, label in db.execute(
            "select year, month, label from (select year, month, "
            "case when revenue < lag(revenue) over w then 'recettes' "
            "when spending < lag(spending) over w then 'dépenses' end as label "
            "from state_monthly window w as (partition by year order by month)) "
            "where label is not null order by year, month"
        )
    ]


def _repeated_contracts(db: sqlite3.Connection) -> int:
    return int(
        db.execute(
            "select count(*) from (select 1 from contracts where declared_amount > 0 "
            "group by buyer_siren, notified_on, lower(subject), declared_amount "
            "having count(*) > 1)"
        ).fetchone()[0]
    )


def quality(candidate: Path, published: Path | None) -> list[str]:
    with _read(candidate) as new:
        warnings = _decreasing_state_months(new)
        if published is None:
            return warnings
        with _read(published) as old:
            series = "select year, value from timeline where series = 'contracts_amount'"
            before = dict(old.execute(series).fetchall())
            for year, value in new.execute(series):
                previous = before.get(year)
                if previous and year < date.today().year and abs(value / previous - 1) > 0.1:
                    warnings.append(
                        f"Marchés notifiés en {year} : {_billions(previous)} → {_billions(value)}"
                    )
            totals = "select siren, name, won_amount, awarded_amount from orgs"
            old_totals = {row[0]: row[2:] for row in old.execute(totals)}
            swings = []
            for siren, name, *amounts in new.execute(totals):
                for label, after, previous in zip(
                    ("remportés", "attribués"),
                    amounts,
                    old_totals.get(siren, (0.0, 0.0)),
                    strict=True,
                ):
                    change = abs(after - previous)
                    if change > 1e9 or (change > 1e8 and change > 0.5 * max(previous, after)):
                        swings.append(
                            (
                                change,
                                f"{name} ({label}) : {_billions(previous)} → {_billions(after)}",
                            )
                        )
            warnings.extend(text for _, text in sorted(swings, reverse=True)[:5])
            repeated_before, repeated_after = _repeated_contracts(old), _repeated_contracts(new)
            if repeated_after > max(repeated_before * 1.2, repeated_before + 500):
                warnings.append(
                    f"Marchés identiques (acheteur, date, objet, montant) : "
                    f"{repeated_before} → {repeated_after}"
                )
    return warnings


def late_sources(database: Path) -> list[str]:
    with _read(database) as db:
        return [
            row[0]
            for row in db.execute(
                "select id from sources where refresh_error is not null "
                "and freshness_retrieval_days > 0 and (checked_at is null "
                "or julianday('now') - julianday(checked_at) > freshness_retrieval_days) "
                "order by id"
            )
        ]

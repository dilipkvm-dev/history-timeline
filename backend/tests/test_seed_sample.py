"""Tests for app.seed_sample: load the prototype sample file twice, then check it."""

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest
from alembic import command
from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from app.models import (
    BorderSnapshot,
    Event,
    EventPolity,
    Person,
    Place,
    Polity,
    PolityKeyFigure,
    Rule,
)
from app.seed_sample import SeedError, seed

BACKEND_DIR = Path(__file__).resolve().parent.parent
SAMPLE_FILE = BACKEND_DIR.parent / "data" / "sample" / "prototype.json"

SAMPLE_SOURCE = "History Timeline prototype (hand-made sample data)"
SAMPLE_LICENCE = "sample data, not for publication"

COUNTED = {
    "polity": Polity,
    "border_snapshot": BorderSnapshot,
    "place": Place,
    "event": Event,
    "event_polity": EventPolity,
    "person": Person,
    "rule": Rule,
    "polity_key_figure": PolityKeyFigure,
}


def run_seed_command() -> str:
    """Run the seed exactly as a person would, and return what it printed."""
    result = subprocess.run(
        [sys.executable, "-m", "app.seed_sample", "../data/sample/prototype.json"],
        cwd=BACKEND_DIR,
        env=os.environ.copy(),
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, result.stderr
    return result.stdout


def table_counts(session: Session) -> dict[str, int]:
    return {
        name: session.scalar(select(func.count()).select_from(model))
        for name, model in COUNTED.items()
    }


def reset_database(alembic_config) -> None:
    command.downgrade(alembic_config, "base")
    command.upgrade(alembic_config, "head")


@pytest.fixture(scope="module")
def seeded_twice(alembic_config, migrated_engine):
    """Start empty, run the seed command twice, and note the counts after each run."""
    reset_database(alembic_config)
    first_output = run_seed_command()
    with Session(migrated_engine) as s:
        counts_after_first = table_counts(s)
    second_output = run_seed_command()
    with Session(migrated_engine) as s:
        counts_after_second = table_counts(s)
    yield {
        "first_output": first_output,
        "second_output": second_output,
        "counts_after_first": counts_after_first,
        "counts_after_second": counts_after_second,
    }
    reset_database(alembic_config)  # leave the database empty for other tests


@pytest.fixture
def db(seeded_twice, migrated_engine):
    with Session(migrated_engine) as s:
        yield s


def test_expected_counts(db):
    counts = table_counts(db)
    assert counts["polity"] == 14
    assert counts["border_snapshot"] == 48
    assert counts["event"] == 37
    assert counts["place"] == 23
    assert counts["rule"] == 107


def test_second_run_changes_no_counts(seeded_twice):
    assert seeded_twice["counts_after_first"] == seeded_twice["counts_after_second"]


def test_ptolemy_v_ruled_the_ptolemaic_polity(db):
    rows = db.execute(
        select(Polity.name, Rule.from_year, Rule.to_year, Rule.title)
        .join(Rule, Rule.polity_id == Polity.id)
        .join(Person, Person.id == Rule.person_id)
        .where(Person.name == "Ptolemy V Epiphanes")
    ).all()
    assert len(rows) == 1
    polity_name, from_year, to_year, title = rows[0]
    assert "Ptolem" in polity_name
    assert (from_year, to_year, title) == (-204, -180, "king")


def test_no_person_created_from_description_rows(db):
    data = json.loads(SAMPLE_FILE.read_text(encoding="utf-8"))
    descriptions = {
        r["description"]
        for p in data["polities"]
        for r in p["rulers"]
        if "description" in r
    }
    assert descriptions, "the sample file should contain description rows"
    names = set(db.scalars(select(Person.name)))
    assert not descriptions & names
    # Every person comes from a named ruler or a key figure, and nothing else.
    expected_names = {
        r["name"] for p in data["polities"] for r in p["rulers"] if "name" in r
    } | {k["name"] for p in data["polities"] for k in p["key_figures"]}
    assert names == expected_names


def test_summary_reports_counts_and_skipped_rows(seeded_twice):
    for output in (seeded_twice["first_output"], seeded_twice["second_output"]):
        assert "Skipped 16 ruler rows" in output
        assert "rule rows" in output and "107" in output


def test_every_record_has_the_files_source_and_licence(db):
    for name, model in COUNTED.items():
        pairs = set(db.execute(select(model.source, model.licence)).all())
        assert pairs == {(SAMPLE_SOURCE, SAMPLE_LICENCE)}, name


def test_events_link_to_their_realms_and_places(db):
    founding = db.scalars(select(Event).where(Event.title == "Founding of Rome")).one()
    assert founding.start_year == -753 and founding.is_circa is True
    place = db.get(Place, founding.place_id)
    assert place.name == "Rome"
    realms = db.scalars(
        select(Polity.name)
        .join(EventPolity, EventPolity.polity_id == Polity.id)
        .where(EventPolity.event_id == founding.id)
    ).all()
    assert realms == ["Rome"]
    assert db.scalar(select(func.count()).select_from(EventPolity)) == 34


def test_key_figures_are_linked_with_their_dates_note(db):
    caesar = db.scalars(select(Person).where(Person.name == "Julius Caesar")).one()
    assert caesar.dates_note == "100–44 BCE"
    realms = db.scalars(
        select(Polity.name)
        .join(PolityKeyFigure, PolityKeyFigure.polity_id == Polity.id)
        .where(PolityKeyFigure.person_id == caesar.id)
    ).all()
    assert realms == ["Rome"]
    assert db.scalar(select(func.count()).select_from(PolityKeyFigure)) == 43


def test_border_shapes_are_stored_as_multipolygons(db):
    types = set(db.scalars(select(func.GeometryType(BorderSnapshot.territory))))
    assert types == {"MULTIPOLYGON"}
    srids = set(db.scalars(select(func.ST_SRID(BorderSnapshot.territory))))
    assert srids == {4326}
    bce = db.scalar(select(func.count()).where(BorderSnapshot.year < 0))
    assert bce > 0


def test_file_without_source_or_licence_is_refused(session):
    with pytest.raises(SeedError, match="source"):
        seed(session, {"licence": "x", "polities": [], "events": []})
    with pytest.raises(SeedError, match="licence"):
        seed(session, {"source": "x", "polities": [], "events": []})


def test_key_figures_table_matches_migration(migrated_engine):
    with migrated_engine.connect() as conn:
        columns = set(
            conn.scalars(
                text(
                    "SELECT column_name FROM information_schema.columns "
                    "WHERE table_schema = 'public' AND table_name = 'polity_key_figure'"
                )
            )
        )
    assert columns == {"polity_id", "person_id", "source", "licence"}

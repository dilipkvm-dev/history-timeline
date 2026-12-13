"""Load the prototype sample data (data/sample/prototype.json) into the database.

Run from the backend/ folder, with DATABASE_URL set:

    python -m app.seed_sample ../data/sample/prototype.json

Safe to run more than once: each record is looked up first and updated if it is
already there, so a second run creates no duplicates.

Every record gets the `source` and `licence` given at the top of the file.
Lookups only match records with that same source, so this script never changes
data that came from anywhere else.
"""

import json
import sys
from collections import Counter
from pathlib import Path
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db import make_engine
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

# What the summary lists, in this order.
SUMMARY_ITEMS = (
    "polities",
    "border snapshots",
    "places",
    "events",
    "event-polity links",
    "people",
    "rule rows",
    "key figures",
)


class SeedError(ValueError):
    """The sample file is missing something the import needs."""


def load_file(path: str | Path) -> dict[str, Any]:
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def _upsert(session: Session, model, key: dict[str, Any], values: dict[str, Any]):
    """Find the row matching `key`; update it with `values`, or create it.

    This is what makes the import safe to run twice.
    """
    # "IS NULL", not "= NULL", so that empty values (e.g. no label) still match.
    conditions = [
        getattr(model, name).is_(None) if value is None else getattr(model, name) == value
        for name, value in key.items()
    ]
    row = session.scalars(select(model).where(*conditions)).one_or_none()
    if row is None:
        row = model(**key, **values)
        session.add(row)
    else:
        for name, value in values.items():
            setattr(row, name, value)
    session.flush()  # give new rows their id, so links can point at them
    return row


def seed(session: Session, data: dict[str, Any]) -> tuple[Counter, int]:
    """Load `data` into the database through `session` (the caller commits).

    Returns how many of each thing are in the file and were loaded, and how
    many ruler rows were skipped because they describe a form of government
    rather than a person.
    """
    source = (data.get("source") or "").strip()
    licence = (data.get("licence") or "").strip()
    if not source or not licence:
        raise SeedError("The file must give a 'source' and a 'licence' at the top.")
    sourced = {"source": source, "licence": licence}

    loaded: Counter = Counter()
    skipped_descriptions = 0
    polity_ids: dict[str, int] = {}  # file key (e.g. "rome") -> polity.id
    person_ids: dict[str, int] = {}  # name -> person.id

    def person_id(name: str, values: dict[str, Any]) -> int:
        if name not in person_ids:
            person = _upsert(session, Person, {"name": name, "source": source}, values)
            person_ids[name] = person.id
            loaded["people"] += 1
        elif values:
            _upsert(session, Person, {"name": name, "source": source}, values)
        return person_ids[name]

    for p in data["polities"]:
        polity = _upsert(
            session,
            Polity,
            {"name": p["name"], "source": source},
            {
                "start_year": p.get("start_year"),
                "end_year": p.get("end_year"),
                "summary": p.get("summary"),
                "government": p.get("government"),
                "licence": licence,
            },
        )
        polity_ids[p["key"]] = polity.id
        loaded["polities"] += 1

        for snap in p.get("snapshots", []):
            territory = func.ST_Multi(
                func.ST_SetSRID(func.ST_GeomFromGeoJSON(json.dumps(snap["territory"])), 4326)
            )
            _upsert(
                session,
                BorderSnapshot,
                {"polity_id": polity.id, "year": snap["year"], "label": snap.get("label")},
                {"territory": territory, **sourced},
            )
            loaded["border snapshots"] += 1

        for ruler in p.get("rulers", []):
            if "name" not in ruler:
                # e.g. "Republic: two consuls elected each year": not a person.
                skipped_descriptions += 1
                continue
            pid = person_id(ruler["name"], {"licence": licence})
            _upsert(
                session,
                Rule,
                {
                    "person_id": pid,
                    "polity_id": polity.id,
                    "from_year": ruler.get("from_year"),
                    "to_year": ruler.get("to_year"),
                },
                {"title": ruler.get("title"), **sourced},
            )
            loaded["rule rows"] += 1

        for figure in p.get("key_figures", []):
            pid = person_id(
                figure["name"], {"dates_note": figure.get("dates_note"), "licence": licence}
            )
            _upsert(
                session,
                PolityKeyFigure,
                {"polity_id": polity.id, "person_id": pid},
                sourced,
            )
            loaded["key figures"] += 1

    place_ids: dict[str, int] = {}  # name -> place.id (one row per distinct place)
    for e in data["events"]:
        place_id = None
        if e.get("place"):
            name = e["place"]["name"]
            if name not in place_ids:
                # The first coordinates seen for a place name are the ones kept.
                place = _upsert(
                    session,
                    Place,
                    {"name": name, "source": source},
                    {"lat": e["place"]["lat"], "lon": e["place"]["lon"], "licence": licence},
                )
                place_ids[name] = place.id
                loaded["places"] += 1
            place_id = place_ids[name]

        event = _upsert(
            session,
            Event,
            {"title": e["title"], "start_year": e["start_year"], "source": source},
            {
                "end_year": e.get("end_year"),
                "category": e.get("category"),
                "is_circa": bool(e.get("is_circa")),
                "place_id": place_id,
                "summary": e.get("summary"),
                "one_liner": e.get("one_liner") or None,
                "licence": licence,
            },
        )
        loaded["events"] += 1

        for key in e.get("polity_keys", []):
            if key not in polity_ids:
                raise SeedError(f"Event {e['title']!r} names unknown realm {key!r}.")
            _upsert(
                session,
                EventPolity,
                {"event_id": event.id, "polity_id": polity_ids[key]},
                sourced,
            )
            loaded["event-polity links"] += 1

    return loaded, skipped_descriptions


def format_summary(loaded: Counter, skipped_descriptions: int) -> str:
    lines = ["Sample data loaded:"]
    width = max(len(item) for item in SUMMARY_ITEMS)
    for item in SUMMARY_ITEMS:
        lines.append(f"  {item:<{width}}  {loaded[item]:>4}")
    lines.append(
        f"Skipped {skipped_descriptions} ruler rows with a description instead of a name "
        "(forms of government or groups, not people)."
    )
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if len(args) != 1:
        print("Usage: python -m app.seed_sample PATH/TO/prototype.json", file=sys.stderr)
        return 2
    data = load_file(args[0])
    engine = make_engine()
    try:
        with Session(engine) as session, session.begin():
            # All or nothing: if anything fails, nothing is saved.
            loaded, skipped = seed(session, data)
    finally:
        engine.dispose()
    print(format_summary(loaded, skipped))
    return 0


if __name__ == "__main__":
    sys.exit(main())

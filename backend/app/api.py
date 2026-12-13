"""Read-only API endpoints: borders, events, polities and rulers.

All years in requests and responses are signed integers: BCE is negative and
there is no year 0. Turning them into "BCE"/"CE" text is the frontend's job.
"""

import json
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy import and_, func, or_, select
from sqlalchemy.orm import Session

from app.db import get_session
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

router = APIRouter()

DbSession = Annotated[Session, Depends(get_session)]

NO_YEAR_ZERO = "There is no year 0. Use -1 for 1 BCE and 1 for 1 CE."


# ---------- Response shapes (also shown on the /docs page) ----------


class PlaceOut(BaseModel):
    name: str
    lat: float
    lon: float


class EventOut(BaseModel):
    id: int
    title: str
    category: str | None
    start_year: int
    end_year: int | None
    is_circa: bool
    place: PlaceOut | None
    summary: str | None
    one_liner: str | None
    polity_ids: list[int]


class KeyFigureOut(BaseModel):
    name: str
    dates_note: str | None


class RulerOut(BaseModel):
    name: str
    title: str | None
    from_year: int | None
    to_year: int | None


class PolityOut(BaseModel):
    id: int
    name: str
    start_year: int | None
    end_year: int | None
    summary: str | None
    government: str | None
    key_figures: list[KeyFigureOut]
    rulers: list[RulerOut]
    snapshot_years: list[int]


class PolityRulersOut(BaseModel):
    polity_id: int
    polity_name: str
    # Everyone ruling this polity in the requested year (usually one person;
    # two in a handover year, or several co-rulers).
    rulers: list[RulerOut]
    # Only filled in when no ruler matches the year.
    government: str | None


# ---------- Endpoints ----------


@router.get("/borders")
def list_borders(session: DbSession) -> dict[str, Any]:
    """Every border snapshot, as one GeoJSON FeatureCollection."""
    rows = session.execute(
        select(
            BorderSnapshot.id,
            BorderSnapshot.polity_id,
            Polity.name,
            BorderSnapshot.year,
            BorderSnapshot.label,
            func.ST_AsGeoJSON(BorderSnapshot.territory),
        )
        .join(Polity, Polity.id == BorderSnapshot.polity_id)
        .order_by(BorderSnapshot.polity_id, BorderSnapshot.year, BorderSnapshot.id)
    ).all()
    return {
        "type": "FeatureCollection",
        "features": [
            {
                "type": "Feature",
                "id": snapshot_id,
                "geometry": json.loads(geometry),
                "properties": {
                    "polity_id": polity_id,
                    "polity_name": polity_name,
                    "year": year,
                    "label": label,
                },
            }
            for snapshot_id, polity_id, polity_name, year, label, geometry in rows
        ],
    }


@router.get("/events")
def list_events(
    session: DbSession,
    category: Annotated[
        str | None,
        Query(description="Comma-separated categories, e.g. war,leader. Leave out for all."),
    ] = None,
) -> list[EventOut]:
    """Events in time order, optionally only some categories."""
    query = (
        select(Event, Place)
        .outerjoin(Place, Place.id == Event.place_id)
        .order_by(Event.start_year, Event.id)
    )
    if category:
        wanted = [c.strip() for c in category.split(",") if c.strip()]
        query = query.where(Event.category.in_(wanted))
    rows = session.execute(query).all()

    polity_ids: dict[int, list[int]] = {}
    event_ids = [event.id for event, _ in rows]
    if event_ids:
        links = session.execute(
            select(EventPolity.event_id, EventPolity.polity_id)
            .where(EventPolity.event_id.in_(event_ids))
            .order_by(EventPolity.event_id, EventPolity.polity_id)
        )
        for event_id, polity_id in links:
            polity_ids.setdefault(event_id, []).append(polity_id)

    return [
        EventOut(
            id=event.id,
            title=event.title,
            category=event.category,
            start_year=event.start_year,
            end_year=event.end_year,
            is_circa=event.is_circa,
            place=PlaceOut(name=place.name, lat=place.lat, lon=place.lon) if place else None,
            summary=event.summary,
            one_liner=event.one_liner,
            polity_ids=polity_ids.get(event.id, []),
        )
        for event, place in rows
    ]


@router.get("/polities/{polity_id}", responses={404: {"description": "No such polity"}})
def get_polity(polity_id: int, session: DbSession) -> PolityOut:
    """One realm's details: summary, government, key figures, rulers, snapshot years."""
    polity = session.get(Polity, polity_id)
    if polity is None:
        raise HTTPException(status_code=404, detail=f"No polity with id {polity_id}.")

    key_figures = session.execute(
        select(Person.name, Person.dates_note)
        .join(PolityKeyFigure, PolityKeyFigure.person_id == Person.id)
        .where(PolityKeyFigure.polity_id == polity_id)
        .order_by(Person.name)
    ).all()
    rulers = session.execute(
        select(Person.name, Rule.title, Rule.from_year, Rule.to_year)
        .join(Rule, Rule.person_id == Person.id)
        .where(Rule.polity_id == polity_id)
        .order_by(Rule.from_year.nulls_last(), Rule.id)
    ).all()
    snapshot_years = session.scalars(
        select(BorderSnapshot.year)
        .where(BorderSnapshot.polity_id == polity_id)
        .distinct()
        .order_by(BorderSnapshot.year)
    ).all()

    return PolityOut(
        id=polity.id,
        name=polity.name,
        start_year=polity.start_year,
        end_year=polity.end_year,
        summary=polity.summary,
        government=polity.government,
        key_figures=[KeyFigureOut(name=n, dates_note=d) for n, d in key_figures],
        rulers=[RulerOut(name=n, title=t, from_year=f, to_year=to) for n, t, f, to in rulers],
        snapshot_years=list(snapshot_years),
    )


@router.get("/rulers", responses={422: {"description": "Year 0 (or not a whole number)"}})
def rulers_in_year(
    session: DbSession,
    year: Annotated[int, Query(description="Signed year: -200 means 200 BCE. Not 0.")],
) -> list[PolityRulersOut]:
    """For each polity that exists in `year`: who ruled it, or else its government."""
    if year == 0:
        raise HTTPException(status_code=422, detail=NO_YEAR_ZERO)

    # A missing start or end year means "unknown" or "continues past our window",
    # so it doesn't rule the polity out.
    polities = session.scalars(
        select(Polity)
        .where(
            or_(Polity.start_year.is_(None), Polity.start_year <= year),
            or_(Polity.end_year.is_(None), Polity.end_year >= year),
        )
        .order_by(Polity.start_year.nulls_first(), Polity.id)
    ).all()

    rulers_by_polity: dict[int, list[RulerOut]] = {}
    matches = session.execute(
        select(Rule.polity_id, Person.name, Rule.title, Rule.from_year, Rule.to_year)
        .join(Person, Person.id == Rule.person_id)
        .where(
            and_(
                Rule.polity_id.in_([p.id for p in polities]),
                Rule.from_year <= year,
                Rule.to_year >= year,
            )
        )
        .order_by(Rule.polity_id, Rule.from_year, Rule.id)
    )
    for polity_id, name, title, from_year, to_year in matches:
        rulers_by_polity.setdefault(polity_id, []).append(
            RulerOut(name=name, title=title, from_year=from_year, to_year=to_year)
        )

    return [
        PolityRulersOut(
            polity_id=p.id,
            polity_name=p.name,
            rulers=rulers_by_polity.get(p.id, []),
            government=None if p.id in rulers_by_polity else p.government,
        )
        for p in polities
    ]

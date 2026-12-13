"""Database tables, described as SQLAlchemy models.

Rules that apply to every table (see CLAUDE.md):

- Years are signed integers. BCE years are negative and there is no year 0,
  so every year column has a check that refuses 0.
- Every table holding historical content has `source` and `licence` columns,
  and both are required. User tables (app_user, saved_item, note) do not.

The tables themselves are created by the Alembic migrations in
`migrations/versions/`. If you change a model here, add a migration too.
"""

from datetime import datetime

from geoalchemy2 import Geometry
from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    MetaData,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

# Predictable names for indexes and constraints, so migrations can refer to them.
NAMING_CONVENTION = {
    "ix": "ix_%(column_0_label)s",
    "uq": "uq_%(table_name)s_%(column_0_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}

# Kinds of thing a user can save. saved_item.item_type must be one of these.
SAVED_ITEM_TYPES = ("event", "person", "polity", "place")

# Wikidata ids look like "Q1048" (Julius Caesar).
WIKIDATA_ID_PATTERN = "^Q[0-9]+$"


class Base(DeclarativeBase):
    metadata = MetaData(naming_convention=NAMING_CONVENTION)


class SourcedMixin:
    """Adds the required `source` and `licence` columns to a table."""

    source: Mapped[str] = mapped_column(Text, nullable=False)
    licence: Mapped[str] = mapped_column(Text, nullable=False)


def not_year_zero(column: str) -> CheckConstraint:
    """A check that refuses year 0, which does not exist."""
    return CheckConstraint(f"{column} <> 0", name=f"{column}_not_zero")


def wikidata_id_format() -> CheckConstraint:
    return CheckConstraint(
        f"wikidata_id ~ '{WIKIDATA_ID_PATTERN}'", name="wikidata_id_format"
    )


class Polity(SourcedMixin, Base):
    """A state, empire, kingdom or other political unit."""

    __tablename__ = "polity"
    __table_args__ = (
        not_year_zero("start_year"),
        not_year_zero("end_year"),
        CheckConstraint("end_year >= start_year", name="years_in_order"),
        wikidata_id_format(),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(Text, nullable=False)
    start_year: Mapped[int | None] = mapped_column(Integer)
    end_year: Mapped[int | None] = mapped_column(Integer)
    summary: Mapped[str | None] = mapped_column(Text)
    government: Mapped[str | None] = mapped_column(Text)
    wikidata_id: Mapped[str | None] = mapped_column(String(32), unique=True)


class BorderSnapshot(SourcedMixin, Base):
    """The territory a polity held in a given year, as a map shape."""

    __tablename__ = "border_snapshot"
    __table_args__ = (
        not_year_zero("year"),
        Index("ix_border_snapshot_territory", "territory", postgresql_using="gist"),
        Index("ix_border_snapshot_polity_id_year", "polity_id", "year"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    polity_id: Mapped[int] = mapped_column(
        ForeignKey("polity.id", ondelete="CASCADE"), nullable=False
    )
    year: Mapped[int] = mapped_column(Integer, nullable=False)
    label: Mapped[str | None] = mapped_column(Text)
    # Longitude/latitude shapes (SRID 4326, the system GPS uses).
    # The spatial index is declared above in __table_args__.
    territory = mapped_column(
        Geometry("MULTIPOLYGON", srid=4326, spatial_index=False), nullable=False
    )


class Place(SourcedMixin, Base):
    """A point on the map where events happen."""

    __tablename__ = "place"
    __table_args__ = (
        CheckConstraint("lat BETWEEN -90 AND 90", name="lat_range"),
        CheckConstraint("lon BETWEEN -180 AND 180", name="lon_range"),
        wikidata_id_format(),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(Text, nullable=False)
    lat: Mapped[float] = mapped_column(Float, nullable=False)
    lon: Mapped[float] = mapped_column(Float, nullable=False)
    wikidata_id: Mapped[str | None] = mapped_column(String(32), unique=True)


class Event(SourcedMixin, Base):
    """Something that happened, at a time and (optionally) a place."""

    __tablename__ = "event"
    __table_args__ = (
        not_year_zero("start_year"),
        not_year_zero("end_year"),
        CheckConstraint("end_year >= start_year", name="years_in_order"),
        wikidata_id_format(),
        Index("ix_event_start_year_end_year", "start_year", "end_year"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    title: Mapped[str] = mapped_column(Text, nullable=False)
    category: Mapped[str | None] = mapped_column(Text)
    start_year: Mapped[int] = mapped_column(Integer, nullable=False)
    end_year: Mapped[int | None] = mapped_column(Integer)
    is_circa: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default="false"
    )
    place_id: Mapped[int | None] = mapped_column(
        ForeignKey("place.id", ondelete="SET NULL"), index=True
    )
    summary: Mapped[str | None] = mapped_column(Text)
    one_liner: Mapped[str | None] = mapped_column(Text)
    wikidata_id: Mapped[str | None] = mapped_column(String(32), unique=True)


class Person(SourcedMixin, Base):
    """A historical person."""

    __tablename__ = "person"
    __table_args__ = (
        not_year_zero("birth_year"),
        not_year_zero("death_year"),
        CheckConstraint("death_year >= birth_year", name="years_in_order"),
        wikidata_id_format(),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(Text, nullable=False)
    birth_year: Mapped[int | None] = mapped_column(Integer)
    death_year: Mapped[int | None] = mapped_column(Integer)
    # Free text for uncertain dates, e.g. "born c. 100 BCE".
    dates_note: Mapped[str | None] = mapped_column(Text)
    wikidata_id: Mapped[str | None] = mapped_column(String(32), unique=True)


class EventPolity(SourcedMixin, Base):
    """Links an event to a polity involved in it (many-to-many)."""

    __tablename__ = "event_polity"

    event_id: Mapped[int] = mapped_column(
        ForeignKey("event.id", ondelete="CASCADE"), primary_key=True
    )
    polity_id: Mapped[int] = mapped_column(
        ForeignKey("polity.id", ondelete="CASCADE"), primary_key=True, index=True
    )


class EventPerson(SourcedMixin, Base):
    """Links an event to a person involved in it (many-to-many)."""

    __tablename__ = "event_person"

    event_id: Mapped[int] = mapped_column(
        ForeignKey("event.id", ondelete="CASCADE"), primary_key=True
    )
    person_id: Mapped[int] = mapped_column(
        ForeignKey("person.id", ondelete="CASCADE"), primary_key=True, index=True
    )


class PolityKeyFigure(SourcedMixin, Base):
    """Links a polity to a person who was one of its key figures (many-to-many)."""

    __tablename__ = "polity_key_figure"

    polity_id: Mapped[int] = mapped_column(
        ForeignKey("polity.id", ondelete="CASCADE"), primary_key=True
    )
    person_id: Mapped[int] = mapped_column(
        ForeignKey("person.id", ondelete="CASCADE"), primary_key=True, index=True
    )


class Rule(SourcedMixin, Base):
    """A person ruling a polity from one year to another."""

    __tablename__ = "rule"
    __table_args__ = (
        not_year_zero("from_year"),
        not_year_zero("to_year"),
        CheckConstraint("to_year >= from_year", name="years_in_order"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    person_id: Mapped[int] = mapped_column(
        ForeignKey("person.id", ondelete="CASCADE"), nullable=False, index=True
    )
    polity_id: Mapped[int] = mapped_column(
        ForeignKey("polity.id", ondelete="CASCADE"), nullable=False, index=True
    )
    # The ruler's title, e.g. "king", "emperor" or "dictator".
    title: Mapped[str | None] = mapped_column(Text)
    from_year: Mapped[int | None] = mapped_column(Integer)
    to_year: Mapped[int | None] = mapped_column(Integer)


class AppUser(Base):
    """Someone using the app. Login details will be added in a later ticket."""

    __tablename__ = "app_user"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    email: Mapped[str] = mapped_column(Text, nullable=False, unique=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class SavedItem(Base):
    """An event, person, polity or place that a user has saved."""

    __tablename__ = "saved_item"
    __table_args__ = (
        CheckConstraint(
            "item_type IN (" + ", ".join(f"'{t}'" for t in SAVED_ITEM_TYPES) + ")",
            name="item_type_known",
        ),
        UniqueConstraint(
            "user_id", "item_type", "item_id", name="uq_saved_item_user_item"
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("app_user.id", ondelete="CASCADE"), nullable=False
    )
    item_type: Mapped[str] = mapped_column(String(16), nullable=False)
    item_id: Mapped[int] = mapped_column(Integer, nullable=False)
    saved_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class Note(Base):
    """A user's own note on something they saved."""

    __tablename__ = "note"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    saved_item_id: Mapped[int] = mapped_column(
        ForeignKey("saved_item.id", ondelete="CASCADE"), nullable=False, index=True
    )
    text: Mapped[str] = mapped_column(Text, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )

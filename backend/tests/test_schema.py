"""Tests for the database schema: run the migrations, then write and read rows."""

import pytest
from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from sqlalchemy import func, inspect, select, text
from sqlalchemy.exc import IntegrityError

from app.models import (
    AppUser,
    Base,
    BorderSnapshot,
    Event,
    EventPerson,
    EventPolity,
    Note,
    Person,
    Place,
    Polity,
    Rule,
    SavedItem,
)

SOURCED = {"source": "test fixture", "licence": "CC0-1.0"}

# A small square around Rome, as a one-part MultiPolygon (longitude latitude).
ROME_SQUARE_WKT = "MULTIPOLYGON(((12 41,13 41,13 42,12 42,12 41)))"

# Our tables live in the "public" schema. Look only there: the postgis/postgis
# image also installs add-ons (e.g. the Tiger geocoder) with tables of their
# own, one of which is also called "place".
SCHEMA = "public"


def public_tables(engine) -> set[str]:
    return set(inspect(engine).get_table_names(schema=SCHEMA))


# Tables holding historical content: each needs source and licence.
HISTORICAL_TABLES = {
    "polity",
    "border_snapshot",
    "place",
    "event",
    "person",
    "event_polity",
    "event_person",
    "rule",
    "polity_key_figure",
}
# Tables holding users' own data: no source or licence.
USER_TABLES = {"app_user", "saved_item", "note"}
EXPECTED_TABLES = HISTORICAL_TABLES | USER_TABLES


def column_names(engine, table) -> set[str]:
    return {c["name"] for c in inspect(engine).get_columns(table, schema=SCHEMA)}


def test_migrations_create_every_table(migrated_engine):
    tables = public_tables(migrated_engine)
    assert EXPECTED_TABLES <= tables


def test_historical_tables_have_source_and_licence(migrated_engine):
    inspector = inspect(migrated_engine)
    for table in HISTORICAL_TABLES:
        columns = {c["name"]: c for c in inspector.get_columns(table, schema=SCHEMA)}
        for name in ("source", "licence"):
            assert name in columns, f"{table} has no {name} column"
            assert columns[name]["nullable"] is False, f"{table}.{name} is optional"


def test_user_tables_have_no_source_or_licence(migrated_engine):
    for table in USER_TABLES:
        assert not {"source", "licence"} & column_names(migrated_engine, table), table


def test_migrations_match_the_models(migrated_engine):
    """If someone changes a model but forgets a migration, this fails."""
    with migrated_engine.connect() as connection:
        context = MigrationContext.configure(
            connection,
            opts={
                "include_object": lambda obj, name, type_, reflected, compare_to: not (
                    type_ == "table" and reflected and compare_to is None
                )
            },
        )
        assert compare_metadata(context, Base.metadata) == []


def test_insert_and_read_back_one_row_per_table(session):
    rome = Polity(
        name="Roman Republic",
        start_year=-509,
        end_year=-27,
        summary="Rome before the emperors.",
        government="Republic",
        wikidata_id="Q17167",
        **SOURCED,
    )
    caesar = Person(
        name="Julius Caesar",
        birth_year=-100,
        death_year=-44,
        dates_note="Born 12 or 13 July 100 BCE",
        wikidata_id="Q1048",
        **SOURCED,
    )
    curia = Place(
        name="Curia of Pompey", lat=41.8955, lon=12.4768, wikidata_id="Q1130218", **SOURCED
    )
    session.add_all([rome, caesar, curia])
    session.flush()

    assassination = Event(
        title="Assassination of Julius Caesar",
        category="politics",
        start_year=-44,
        end_year=-44,
        is_circa=False,
        place_id=curia.id,
        summary="Caesar is killed by senators on the Ides of March.",
        one_liner="Caesar is stabbed in the Senate.",
        wikidata_id="Q202161",
        **SOURCED,
    )
    snapshot = BorderSnapshot(
        polity_id=rome.id,
        year=-44,
        label="Roman Republic in 44 BCE",
        territory=f"SRID=4326;{ROME_SQUARE_WKT}",
        **SOURCED,
    )
    dictatorship = Rule(
        person_id=caesar.id,
        polity_id=rome.id,
        title="dictator",
        from_year=-49,
        to_year=-44,
        **SOURCED,
    )
    user = AppUser(email="reader@example.com")
    session.add_all([assassination, snapshot, dictatorship, user])
    session.flush()

    session.add_all(
        [
            EventPolity(event_id=assassination.id, polity_id=rome.id, **SOURCED),
            EventPerson(event_id=assassination.id, person_id=caesar.id, **SOURCED),
        ]
    )
    saved = SavedItem(user_id=user.id, item_type="event", item_id=assassination.id)
    session.add(saved)
    session.flush()
    session.add(Note(saved_item_id=saved.id, text="Read Plutarch on this."))
    session.flush()
    session.expunge_all()  # forget cached objects, so the reads below hit the database

    got_rome = session.scalars(select(Polity)).one()
    assert (got_rome.name, got_rome.start_year, got_rome.end_year) == (
        "Roman Republic",
        -509,
        -27,
    )
    assert got_rome.source == "test fixture" and got_rome.licence == "CC0-1.0"
    assert got_rome.wikidata_id == "Q17167"

    got_caesar = session.scalars(select(Person)).one()
    assert (got_caesar.birth_year, got_caesar.death_year) == (-100, -44)
    assert got_caesar.wikidata_id == "Q1048"

    got_place = session.scalars(select(Place)).one()
    assert (got_place.lat, got_place.lon) == (41.8955, 12.4768)

    got_event = session.scalars(select(Event)).one()
    assert got_event.start_year == -44
    assert got_event.is_circa is False
    assert got_event.place_id == got_place.id

    shape_wkt, shape_srid, shape_type = session.execute(
        select(
            func.ST_AsText(BorderSnapshot.territory),
            func.ST_SRID(BorderSnapshot.territory),
            func.GeometryType(BorderSnapshot.territory),
        )
    ).one()
    assert shape_wkt == ROME_SQUARE_WKT
    assert shape_srid == 4326
    assert shape_type == "MULTIPOLYGON"
    assert session.scalars(select(BorderSnapshot.year)).one() == -44

    got_rule = session.scalars(select(Rule)).one()
    assert (got_rule.title, got_rule.from_year, got_rule.to_year) == (
        "dictator",
        -49,
        -44,
    )

    assert session.scalars(select(EventPolity)).one().polity_id == got_rome.id
    assert session.scalars(select(EventPerson)).one().person_id == got_caesar.id

    got_user = session.scalars(select(AppUser)).one()
    assert got_user.email == "reader@example.com"
    assert got_user.created_at is not None

    got_saved = session.scalars(select(SavedItem)).one()
    assert (got_saved.item_type, got_saved.item_id) == ("event", got_event.id)
    assert got_saved.saved_at is not None

    got_note = session.scalars(select(Note)).one()
    assert got_note.text == "Read Plutarch on this."
    assert got_note.updated_at is not None


def test_border_shape_can_be_searched_by_location(session):
    rome = Polity(name="Rome", **SOURCED)
    session.add(rome)
    session.flush()
    session.add(
        BorderSnapshot(
            polity_id=rome.id,
            year=-44,
            territory=f"SRID=4326;{ROME_SQUARE_WKT}",
            **SOURCED,
        )
    )
    session.flush()
    inside = func.ST_SetSRID(func.ST_MakePoint(12.5, 41.9), 4326)
    outside = func.ST_SetSRID(func.ST_MakePoint(2.35, 48.85), 4326)  # Paris
    contains = func.ST_Contains(BorderSnapshot.territory, inside)
    assert session.scalars(select(BorderSnapshot.id).where(contains)).one_or_none()
    contains = func.ST_Contains(BorderSnapshot.territory, outside)
    assert session.scalars(select(BorderSnapshot.id).where(contains)).one_or_none() is None


@pytest.mark.parametrize(
    "make_row",
    [
        lambda: Polity(name="Nowhere", start_year=0, **SOURCED),
        lambda: Event(title="Nothing", start_year=0, **SOURCED),
        lambda: Person(name="Nobody", birth_year=0, **SOURCED),
    ],
    ids=["polity", "event", "person"],
)
def test_year_zero_is_refused(session, make_row):
    session.add(make_row())
    with pytest.raises(IntegrityError, match="not_zero"):
        session.flush()


def test_end_year_before_start_year_is_refused(session):
    session.add(Event(title="Backwards", start_year=-44, end_year=-100, **SOURCED))
    with pytest.raises(IntegrityError, match="years_in_order"):
        session.flush()


def test_missing_source_is_refused(session):
    session.add(Place(name="Unknown", lat=0, lon=0, licence="CC0-1.0"))
    with pytest.raises(IntegrityError, match="source"):
        session.flush()


@pytest.mark.parametrize("model", [Person, Polity], ids=["person", "polity"])
def test_badly_formed_wikidata_id_is_refused(session, model):
    session.add(model(name="Typo", wikidata_id="1048", **SOURCED))
    with pytest.raises(IntegrityError, match="wikidata_id_format"):
        session.flush()


def test_unknown_saved_item_type_is_refused(session):
    user = AppUser(email="someone@example.com")
    session.add(user)
    session.flush()
    session.add(SavedItem(user_id=user.id, item_type="banana", item_id=1))
    with pytest.raises(IntegrityError, match="item_type_known"):
        session.flush()


def test_polity_wikidata_id_must_be_unique(session):
    session.add(Polity(name="Roman Republic", wikidata_id="Q17167", **SOURCED))
    session.flush()
    session.add(Polity(name="Duplicate", wikidata_id="Q17167", **SOURCED))
    with pytest.raises(IntegrityError, match="uq_polity_wikidata_id"):
        session.flush()


def test_migration_0002_rolls_back_cleanly_with_data(alembic_config, migrated_engine):
    """Undo migration 0002 while user rows exist, check 0001's layout is back,
    then redo it. Rows in the user tables must survive both directions."""
    with migrated_engine.begin() as conn:
        user_id = conn.execute(
            text("INSERT INTO app_user (email) VALUES ('kept@example.com') RETURNING id")
        ).scalar_one()
        saved_id = conn.execute(
            text(
                "INSERT INTO saved_item (user_id, item_type, item_id) "
                "VALUES (:u, 'event', 1) RETURNING id"
            ),
            {"u": user_id},
        ).scalar_one()
        conn.execute(
            text("INSERT INTO note (saved_item_id, text) VALUES (:s, 'kept note')"),
            {"s": saved_id},
        )

    command.downgrade(alembic_config, "0001")

    assert "wikidata_id" not in column_names(migrated_engine, "polity")
    assert "title" not in column_names(migrated_engine, "rule")
    with migrated_engine.connect() as conn:
        for table in USER_TABLES:
            assert {"source", "licence"} <= column_names(migrated_engine, table)
            rows = conn.execute(text(f"SELECT source, licence FROM {table}")).all()
            assert rows == [("user", "user-owned")], table

    command.upgrade(alembic_config, "head")

    assert "wikidata_id" in column_names(migrated_engine, "polity")
    assert "title" in column_names(migrated_engine, "rule")
    with migrated_engine.connect() as conn:
        for table in USER_TABLES:
            assert not {"source", "licence"} & column_names(migrated_engine, table)
        assert conn.execute(text("SELECT text FROM note")).scalar_one() == "kept note"

    # Leave the database empty again for any test that runs after this one.
    command.downgrade(alembic_config, "base")
    command.upgrade(alembic_config, "head")


def test_migrations_can_be_undone_and_redone(alembic_config, migrated_engine):
    command.downgrade(alembic_config, "base")
    assert not EXPECTED_TABLES & public_tables(migrated_engine)
    command.upgrade(alembic_config, "head")
    assert EXPECTED_TABLES <= public_tables(migrated_engine)

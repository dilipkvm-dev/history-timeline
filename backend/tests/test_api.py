"""Tests for the read-only API, run against the seeded sample data."""

from pathlib import Path

import pytest
from alembic import command
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.main import app
from app.models import Polity
from app.seed_sample import load_file, seed

SAMPLE_FILE = Path(__file__).resolve().parents[2] / "data" / "sample" / "prototype.json"


def reset_database(alembic_config) -> None:
    command.downgrade(alembic_config, "base")
    command.upgrade(alembic_config, "head")


@pytest.fixture(scope="module")
def client(alembic_config, migrated_engine):
    """An empty database with the sample data loaded, and a client for the API."""
    reset_database(alembic_config)
    with Session(migrated_engine) as s, s.begin():
        seed(s, load_file(SAMPLE_FILE))
    yield TestClient(app)
    reset_database(alembic_config)  # leave the database empty for other tests


@pytest.fixture(scope="module")
def polity_ids(client, migrated_engine) -> dict[str, int]:
    with Session(migrated_engine) as s:
        return {name: id_ for id_, name in s.execute(select(Polity.id, Polity.name))}


# ---------- /borders ----------


def test_borders_returns_48_features(client):
    body = client.get("/borders").json()
    assert body["type"] == "FeatureCollection"
    assert len(body["features"]) == 48


def test_border_features_have_polity_year_label_and_shape(client, polity_ids):
    features = client.get("/borders").json()["features"]
    first_rome = next(
        f for f in features if f["properties"]["polity_id"] == polity_ids["Rome"]
    )
    assert first_rome["properties"] == {
        "polity_id": polity_ids["Rome"],
        "polity_name": "Rome",
        "year": -753,
        "label": "Kingdom",
    }
    assert first_rome["geometry"]["type"] == "MultiPolygon"
    assert first_rome["geometry"]["coordinates"][0][0][0] == [12, 42.4]


# ---------- /events ----------


def test_all_events_without_filter(client):
    events = client.get("/events").json()
    assert len(events) == 37
    years = [e["start_year"] for e in events]
    assert years == sorted(years)


def test_events_category_war_returns_only_wars(client):
    events = client.get("/events", params={"category": "war"}).json()
    assert events, "the sample data has wars"
    assert {e["category"] for e in events} == {"war"}


def test_events_several_categories(client):
    events = client.get("/events", params={"category": "war,leader"}).json()
    assert {e["category"] for e in events} == {"war", "leader"}
    wars = client.get("/events", params={"category": "war"}).json()
    leaders = client.get("/events", params={"category": "leader"}).json()
    assert len(events) == len(wars) + len(leaders)


def test_event_fields(client, polity_ids):
    events = client.get("/events", params={"category": "leader"}).json()
    founding = next(e for e in events if e["title"] == "Founding of Rome")
    assert founding["start_year"] == -753
    assert founding["end_year"] == -753
    assert founding["is_circa"] is True
    assert founding["place"]["name"] == "Rome"
    assert {"lat", "lon"} <= founding["place"].keys()
    assert founding["summary"].startswith("By tradition Romulus")
    assert founding["one_liner"] is None
    assert founding["polity_ids"] == [polity_ids["Rome"]]


def test_unknown_category_returns_no_events(client):
    assert client.get("/events", params={"category": "dragons"}).json() == []


# ---------- /polities/{id} ----------


def test_polity_details(client, polity_ids):
    body = client.get(f"/polities/{polity_ids['Ptolemaic Egypt']}").json()
    assert body["name"] == "Ptolemaic Egypt"
    assert (body["start_year"], body["end_year"]) == (-305, -30)
    assert body["summary"]
    assert "government" in body
    assert {"name": "Ptolemy V Epiphanes", "title": "king", "from_year": -204, "to_year": -180} in body["rulers"]
    from_years = [r["from_year"] for r in body["rulers"]]
    assert from_years == sorted(from_years)
    assert any(k["name"] == "Cleopatra VII" for k in body["key_figures"])
    assert all(set(k) == {"name", "dates_note"} for k in body["key_figures"])
    assert body["snapshot_years"] == sorted(body["snapshot_years"])
    assert body["snapshot_years"]


def test_polity_government_text(client, polity_ids):
    body = client.get(f"/polities/{polity_ids['Carthage']}").json()
    assert body["government"] == "elected magistrates (suffetes) and a council of elders"


def test_unknown_polity_returns_404(client):
    response = client.get("/polities/999999")
    assert response.status_code == 404
    assert response.json() == {"detail": "No polity with id 999999."}


# ---------- /rulers ----------


def test_rulers_in_200_bce_include_ptolemy_v(client, polity_ids):
    body = client.get("/rulers", params={"year": -200}).json()
    ptolemaic = next(p for p in body if p["polity_id"] == polity_ids["Ptolemaic Egypt"])
    assert ptolemaic["polity_name"] == "Ptolemaic Egypt"
    assert [r["name"] for r in ptolemaic["rulers"]] == ["Ptolemy V Epiphanes"]
    assert ptolemaic["rulers"][0]["title"] == "king"
    assert ptolemaic["government"] is None


def test_rulers_only_lists_polities_existing_that_year(client):
    names = {p["polity_name"] for p in client.get("/rulers", params={"year": -200}).json()}
    assert {"Rome", "Carthage", "Ptolemaic Egypt", "Seleucid Empire", "Macedon"} <= names
    assert "Persian Empire" not in names  # ended 330 BCE
    assert "Vandal Kingdom" not in names  # began 429 CE


def test_rulers_falls_back_to_government_text(client):
    body = client.get("/rulers", params={"year": -200}).json()
    carthage = next(p for p in body if p["polity_name"] == "Carthage")
    assert carthage["rulers"] == []
    assert carthage["government"] == "elected magistrates (suffetes) and a council of elders"


def test_year_zero_is_rejected(client):
    response = client.get("/rulers", params={"year": 0})
    assert response.status_code == 422
    assert "no year 0" in response.json()["detail"]


def test_year_must_be_a_whole_number(client):
    assert client.get("/rulers", params={"year": "soon"}).status_code == 422
    assert client.get("/rulers").status_code == 422

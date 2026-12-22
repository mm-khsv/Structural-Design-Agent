from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app.db.session import get_db
from app.main import app
from app.modules.physical_structure.models import Building, Level
from app.modules.projects.models import Project


@pytest.fixture
def client(db_session):
    def override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = override_get_db

    with TestClient(app) as test_client:
        yield test_client

    app.dependency_overrides.clear()


def create_project(client):
    project_type = client.post(
        "/api/v1/project-types",
        json={
            "code": f"LHR-{uuid4().hex[:8]}",
            "name": "Level Height Router Type",
        },
    )
    assert project_type.status_code == 201

    project = client.post(
        "/api/v1/projects",
        json={
            "name": "Level Height Router Project",
            "project_type_id": project_type.json()["id"],
        },
    )
    assert project.status_code == 201

    return project.json()["id"]


def create_building_and_level(db_session, project_id):
    building = Building(
        project_id=project_id,
        name="Main Building",
        node_type="BUILDING",
        lifecycle_status="ACTIVE",
    )
    db_session.add(building)
    db_session.flush()

    level = Level(
        building_id=building.id,
        name="Ground Floor",
        level_type="GROUND",
        composition_type="ELEMENT",
        lifecycle_status="ACTIVE",
    )
    db_session.add(level)
    db_session.flush()

    return building.id, level.id


def height_path(project_id, building_id, level_id):
    return (
        f"/api/v1/projects/{project_id}"
        f"/buildings/{building_id}"
        f"/levels/{level_id}/heights"
    )


def valid_payload(**overrides):
    payload = {
        "height_type": "GROSS_HEIGHT",
        "value": "3.5000",
        "unit": "m",
    }
    payload.update(overrides)
    return payload


def test_create_get_list_and_patch_height(client, db_session):
    project_id = create_project(client)
    building_id, level_id = create_building_and_level(
        db_session,
        project_id,
    )
    path = height_path(project_id, building_id, level_id)

    created = client.post(path, json=valid_payload())
    assert created.status_code == 201

    height = created.json()
    assert height["level_id"] == str(level_id)
    assert height["height_type"] == "GROSS_HEIGHT"
    assert height["value"] == "3.5000"

    detail = client.get(f"{path}/{height['id']}")
    assert detail.status_code == 200
    assert detail.json()["id"] == height["id"]

    listing = client.get(path)
    assert listing.status_code == 200
    assert len(listing.json()) == 1

    updated = client.patch(
        f"{path}/{height['id']}",
        json={"height_type": "NET_HEIGHT", "value": "3.1000"},
    )
    assert updated.status_code == 200
    assert updated.json()["height_type"] == "NET_HEIGHT"
    assert updated.json()["value"] == "3.1000"


def test_multiple_same_type_heights_are_allowed(client, db_session):
    project_id = create_project(client)
    building_id, level_id = create_building_and_level(
        db_session,
        project_id,
    )
    path = height_path(project_id, building_id, level_id)

    first = client.post(path, json=valid_payload())
    second = client.post(
        path,
        json=valid_payload(value="3.6500"),
    )

    assert first.status_code == 201
    assert second.status_code == 201

    listing = client.get(path)
    assert listing.status_code == 200
    assert len(listing.json()) == 2


@pytest.mark.parametrize(
    "payload",
    [
        {"height_type": "INVALID", "value": "3.5"},
        {"height_type": "GROSS_HEIGHT", "value": "0"},
        {"height_type": "GROSS_HEIGHT", "value": "-1"},
        {"height_type": "GROSS_HEIGHT", "value": "3.5", "unit": "   "},
    ],
)
def test_invalid_height_payload_returns_422(
    client,
    db_session,
    payload,
):
    project_id = create_project(client)
    building_id, level_id = create_building_and_level(
        db_session,
        project_id,
    )

    response = client.post(
        height_path(project_id, building_id, level_id),
        json=payload,
    )
    assert response.status_code == 422


def test_empty_patch_returns_422(client, db_session):
    project_id = create_project(client)
    building_id, level_id = create_building_and_level(
        db_session,
        project_id,
    )

    response = client.patch(
        f"{height_path(project_id, building_id, level_id)}/{uuid4()}",
        json={},
    )
    assert response.status_code == 422


def test_nonexistent_height_get_returns_404(client, db_session):
    project_id = create_project(client)
    building_id, level_id = create_building_and_level(
        db_session,
        project_id,
    )

    response = client.get(f"{height_path(project_id, building_id, level_id)}/{uuid4()}")
    assert response.status_code == 404


def test_nonexistent_height_patch_returns_404(client, db_session):
    project_id = create_project(client)
    building_id, level_id = create_building_and_level(
        db_session,
        project_id,
    )

    response = client.patch(
        f"{height_path(project_id, building_id, level_id)}/{uuid4()}",
        json={"value": "2.0"},
    )
    assert response.status_code == 404


def test_height_cannot_be_accessed_through_another_level(
    client,
    db_session,
):
    project_id = create_project(client)
    building_id, level_id = create_building_and_level(
        db_session,
        project_id,
    )
    path = height_path(project_id, building_id, level_id)

    created = client.post(path, json=valid_payload())
    assert created.status_code == 201

    other_level = Level(
        building_id=building_id,
        name="First Floor",
        level_type="FLOOR",
        composition_type="ELEMENT",
        lifecycle_status="ACTIVE",
    )
    db_session.add(other_level)
    db_session.flush()

    response = client.get(
        f"{height_path(project_id, building_id, other_level.id)}/{created.json()['id']}"
    )
    assert response.status_code == 404


def test_archived_project_rejects_height_creation(client, db_session):
    project_id = create_project(client)
    building_id, level_id = create_building_and_level(
        db_session,
        project_id,
    )

    project = db_session.get(Project, project_id)
    assert project is not None
    project.record_status = "ARCHIVED"
    db_session.flush()

    response = client.post(
        height_path(project_id, building_id, level_id),
        json=valid_payload(),
    )
    assert response.status_code == 409

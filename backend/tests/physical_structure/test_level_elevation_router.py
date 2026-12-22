from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app.db.session import get_db
from app.main import app
from app.modules.physical_structure.models import Building, Level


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
            "code": f"ELR-{uuid4().hex[:8]}",
            "name": "Elevation Router Test Type",
        },
    )
    assert project_type.status_code == 201

    project = client.post(
        "/api/v1/projects",
        json={
            "name": "Elevation Router Test Project",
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


def create_datum(client, project_id):
    return client.post(
        f"/api/v1/projects/{project_id}/vertical-datums",
        json={
            "code": f"VD-{uuid4().hex[:8]}",
            "name": "Project Datum",
            "datum_type": "PROJECT_LOCAL",
        },
    )


def elevation_path(project_id, building_id, level_id):
    return (
        f"/api/v1/projects/{project_id}"
        f"/buildings/{building_id}"
        f"/levels/{level_id}/elevations"
    )


def test_create_get_and_list_elevation(client, db_session):
    project_id = create_project(client)
    building_id, level_id = create_building_and_level(
        db_session,
        project_id,
    )

    created = client.post(
        elevation_path(project_id, building_id, level_id),
        json={
            "elevation_type": "SSL",
            "reference_type": "RELATIVE",
            "value": "0.1500",
            "unit": "m",
            "context_code": "ZONE-A",
        },
    )

    assert created.status_code == 201
    elevation = created.json()
    assert elevation["level_id"] == str(level_id)
    assert elevation["elevation_type"] == "SSL"
    assert elevation["value"] == "0.1500"
    assert elevation["context_code"] == "ZONE-A"

    detail = client.get(
        f"{elevation_path(project_id, building_id, level_id)}/{elevation['id']}"
    )
    assert detail.status_code == 200
    assert detail.json()["id"] == elevation["id"]

    listing = client.get(elevation_path(project_id, building_id, level_id))
    assert listing.status_code == 200
    assert len(listing.json()) == 1


def test_create_absolute_elevation_with_datum(client, db_session):
    project_id = create_project(client)
    building_id, level_id = create_building_and_level(
        db_session,
        project_id,
    )

    datum = create_datum(client, project_id)
    assert datum.status_code == 201

    response = client.post(
        elevation_path(project_id, building_id, level_id),
        json={
            "elevation_type": "FFL",
            "reference_type": "ABSOLUTE",
            "value": "125.4500",
            "vertical_datum_id": datum.json()["id"],
        },
    )

    assert response.status_code == 201
    assert response.json()["vertical_datum_id"] == datum.json()["id"]


def test_absolute_elevation_without_datum_returns_422(
    client,
    db_session,
):
    project_id = create_project(client)
    building_id, level_id = create_building_and_level(
        db_session,
        project_id,
    )

    response = client.post(
        elevation_path(project_id, building_id, level_id),
        json={
            "elevation_type": "SSL",
            "reference_type": "ABSOLUTE",
            "value": "10.0",
        },
    )

    assert response.status_code == 422


def test_foreign_project_datum_returns_404(client, db_session):
    first_project_id = create_project(client)
    second_project_id = create_project(client)

    building_id, level_id = create_building_and_level(
        db_session,
        second_project_id,
    )

    datum = create_datum(client, first_project_id)
    assert datum.status_code == 201

    response = client.post(
        elevation_path(second_project_id, building_id, level_id),
        json={
            "elevation_type": "SSL",
            "reference_type": "ABSOLUTE",
            "value": "10.0",
            "vertical_datum_id": datum.json()["id"],
        },
    )

    assert response.status_code == 404


def test_multiple_same_type_elevations_are_allowed(client, db_session):
    project_id = create_project(client)
    building_id, level_id = create_building_and_level(
        db_session,
        project_id,
    )
    path = elevation_path(project_id, building_id, level_id)

    first = client.post(
        path,
        json={
            "elevation_type": "SSL",
            "reference_type": "RELATIVE",
            "value": "0.0",
            "context_code": "ZONE-A",
        },
    )
    second = client.post(
        path,
        json={
            "elevation_type": "SSL",
            "reference_type": "RELATIVE",
            "value": "0.2",
            "context_code": "ZONE-B",
        },
    )

    assert first.status_code == 201
    assert second.status_code == 201

    listing = client.get(path)
    assert listing.status_code == 200
    assert len(listing.json()) == 2


def test_patch_elevation_value(client, db_session):
    project_id = create_project(client)
    building_id, level_id = create_building_and_level(
        db_session,
        project_id,
    )
    path = elevation_path(project_id, building_id, level_id)

    created = client.post(
        path,
        json={
            "elevation_type": "SSL",
            "reference_type": "RELATIVE",
            "value": "0.0",
        },
    )
    assert created.status_code == 201

    response = client.patch(
        f"{path}/{created.json()['id']}",
        json={"value": "3.2500"},
    )

    assert response.status_code == 200
    assert response.json()["value"] == "3.2500"


def test_empty_patch_returns_422(client, db_session):
    project_id = create_project(client)
    building_id, level_id = create_building_and_level(
        db_session,
        project_id,
    )

    response = client.patch(
        f"{elevation_path(project_id, building_id, level_id)}/{uuid4()}",
        json={},
    )

    assert response.status_code == 422


def test_nonexistent_elevation_get_returns_404(client, db_session):
    project_id = create_project(client)
    building_id, level_id = create_building_and_level(
        db_session,
        project_id,
    )

    response = client.get(
        f"{elevation_path(project_id, building_id, level_id)}/{uuid4()}"
    )

    assert response.status_code == 404


def test_nonexistent_elevation_patch_returns_404(client, db_session):
    project_id = create_project(client)
    building_id, level_id = create_building_and_level(
        db_session,
        project_id,
    )

    response = client.patch(
        f"{elevation_path(project_id, building_id, level_id)}/{uuid4()}",
        json={"value": "2.0"},
    )

    assert response.status_code == 404


def test_invalid_elevation_type_returns_422(client, db_session):
    project_id = create_project(client)
    building_id, level_id = create_building_and_level(
        db_session,
        project_id,
    )

    response = client.post(
        elevation_path(project_id, building_id, level_id),
        json={
            "elevation_type": "INVALID",
            "reference_type": "RELATIVE",
            "value": "0.0",
        },
    )

    assert response.status_code == 422

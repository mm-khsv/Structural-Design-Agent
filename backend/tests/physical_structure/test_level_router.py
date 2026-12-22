from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app.db.session import get_db
from app.main import app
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
            "code": f"LEVEL-{uuid4().hex[:8]}",
            "name": "Level Test Type",
        },
    )
    assert project_type.status_code == 201

    project = client.post(
        "/api/v1/projects",
        json={
            "name": "Level Test Project",
            "project_type_id": project_type.json()["id"],
        },
    )
    assert project.status_code == 201

    return project.json()["id"]


def create_building(client, project_id, **overrides):
    payload = {
        "name": "Level Test Building",
        "code": f"BLD-{uuid4().hex[:8]}",
    }
    payload.update(overrides)

    return client.post(
        f"/api/v1/projects/{project_id}/buildings",
        json=payload,
    )


def create_level(client, project_id, building_id, **overrides):
    payload = {
        "name": "Test Level",
        "level_type": "FLOOR",
    }
    payload.update(overrides)

    return client.post(
        f"/api/v1/projects/{project_id}/buildings/"
        f"{building_id}/levels",
        json=payload,
    )


def test_create_and_get_level(client):
    project_id = create_project(client)

    building = create_building(client, project_id)
    assert building.status_code == 201
    building_id = building.json()["id"]

    created = create_level(
        client,
        project_id,
        building_id,
        name="Ground Floor",
        level_type="GROUND",
    )

    assert created.status_code == 201
    assert created.json()["name"] == "Ground Floor"
    assert created.json()["level_type"] == "GROUND"
    assert created.json()["lifecycle_status"] == "ACTIVE"

    level_id = created.json()["id"]

    retrieved = client.get(
        f"/api/v1/projects/{project_id}/buildings/"
        f"{building_id}/levels/{level_id}"
    )

    assert retrieved.status_code == 200
    assert retrieved.json()["id"] == level_id


def test_list_levels(client):
    project_id = create_project(client)

    building = create_building(client, project_id)
    assert building.status_code == 201
    building_id = building.json()["id"]

    first = create_level(
        client,
        project_id,
        building_id,
        name="Ground Floor",
    )
    second = create_level(
        client,
        project_id,
        building_id,
        name="First Floor",
    )

    assert first.status_code == 201
    assert second.status_code == 201

    response = client.get(
        f"/api/v1/projects/{project_id}/buildings/"
        f"{building_id}/levels"
    )

    assert response.status_code == 200
    assert len(response.json()) == 2


def test_list_levels_can_exclude_inactive(client):
    project_id = create_project(client)

    building = create_building(client, project_id)
    assert building.status_code == 201
    building_id = building.json()["id"]

    active = create_level(
        client,
        project_id,
        building_id,
        name="Active Level",
    )
    inactive = create_level(
        client,
        project_id,
        building_id,
        name="Inactive Level",
    )

    assert active.status_code == 201
    assert inactive.status_code == 201

    lifecycle = client.patch(
        f"/api/v1/projects/{project_id}/buildings/"
        f"{building_id}/levels/{inactive.json()['id']}/lifecycle",
        json={"lifecycle_status": "INACTIVE"},
    )
    assert lifecycle.status_code == 200

    response = client.get(
        f"/api/v1/projects/{project_id}/buildings/"
        f"{building_id}/levels",
        params={"include_inactive": False},
    )

    assert response.status_code == 200
    assert len(response.json()) == 1
    assert response.json()[0]["id"] == active.json()["id"]


def test_update_level(client):
    project_id = create_project(client)

    building = create_building(client, project_id)
    assert building.status_code == 201
    building_id = building.json()["id"]

    level = create_level(
        client,
        project_id,
        building_id,
        name="Old Name",
    )
    assert level.status_code == 201

    response = client.patch(
        f"/api/v1/projects/{project_id}/buildings/"
        f"{building_id}/levels/{level.json()['id']}",
        json={
            "name": "Updated Name",
            "level_type": "MEZZANINE",
            "sort_order": 5,
        },
    )

    assert response.status_code == 200
    assert response.json()["name"] == "Updated Name"
    assert response.json()["level_type"] == "MEZZANINE"
    assert response.json()["sort_order"] == 5


def test_update_level_rejects_empty_payload(client):
    project_id = create_project(client)

    building = create_building(client, project_id)
    assert building.status_code == 201
    building_id = building.json()["id"]

    level = create_level(client, project_id, building_id)
    assert level.status_code == 201

    response = client.patch(
        f"/api/v1/projects/{project_id}/buildings/"
        f"{building_id}/levels/{level.json()['id']}",
        json={},
    )

    assert response.status_code == 422


def test_change_level_lifecycle(client):
    project_id = create_project(client)

    building = create_building(client, project_id)
    assert building.status_code == 201
    building_id = building.json()["id"]

    level = create_level(client, project_id, building_id)
    assert level.status_code == 201

    response = client.patch(
        f"/api/v1/projects/{project_id}/buildings/"
        f"{building_id}/levels/{level.json()['id']}/lifecycle",
        json={"lifecycle_status": "INACTIVE"},
    )

    assert response.status_code == 200
    assert response.json()["lifecycle_status"] == "INACTIVE"


def test_get_nonexistent_level_returns_404(client):
    project_id = create_project(client)

    building = create_building(client, project_id)
    assert building.status_code == 201
    building_id = building.json()["id"]

    response = client.get(
        f"/api/v1/projects/{project_id}/buildings/"
        f"{building_id}/levels/{uuid4()}"
    )

    assert response.status_code == 404


def test_level_cannot_be_accessed_through_another_building(client):
    project_id = create_project(client)

    first_building = create_building(client, project_id)
    second_building = create_building(client, project_id)

    assert first_building.status_code == 201
    assert second_building.status_code == 201

    first_building_id = first_building.json()["id"]
    second_building_id = second_building.json()["id"]

    level = create_level(
        client,
        project_id,
        first_building_id,
    )
    assert level.status_code == 201

    response = client.get(
        f"/api/v1/projects/{project_id}/buildings/"
        f"{second_building_id}/levels/{level.json()['id']}"
    )

    assert response.status_code == 404


def test_create_level_with_invalid_type_returns_422(client):
    project_id = create_project(client)

    building = create_building(client, project_id)
    assert building.status_code == 201

    response = create_level(
        client,
        project_id,
        building.json()["id"],
        level_type="INVALID_LEVEL_TYPE",
    )

    assert response.status_code == 422


def test_archived_project_rejects_level_creation(
    client,
    db_session,
):
    project_id = create_project(client)

    building = create_building(client, project_id)
    assert building.status_code == 201
    building_id = building.json()["id"]

    project = db_session.get(Project, project_id)
    project.record_status = "ARCHIVED"
    db_session.flush()

    response = create_level(
        client,
        project_id,
        building_id,
        name="Forbidden Level",
    )

    assert response.status_code == 409


def test_create_child_level_under_inactive_parent_returns_422(client):
    project_id = create_project(client)

    building = create_building(client, project_id)
    assert building.status_code == 201
    building_id = building.json()["id"]

    parent = create_level(
        client,
        project_id,
        building_id,
        name="Inactive Parent",
    )
    assert parent.status_code == 201

    lifecycle = client.patch(
        f"/api/v1/projects/{project_id}/buildings/"
        f"{building_id}/levels/{parent.json()['id']}/lifecycle",
        json={"lifecycle_status": "INACTIVE"},
    )
    assert lifecycle.status_code == 200

    response = create_level(
        client,
        project_id,
        building_id,
        name="Invalid Child",
        parent_level_id=parent.json()["id"],
    )

    assert response.status_code == 422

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
            "code": f"BLDG-{uuid4().hex[:8]}",
            "name": "Building Test Type",
        },
    )
    assert project_type.status_code == 201

    project = client.post(
        "/api/v1/projects",
        json={
            "name": "Building Test Project",
            "project_type_id": project_type.json()["id"],
        },
    )
    assert project.status_code == 201

    return project.json()["id"]


def create_building(client, project_id, **overrides):
    payload = {
        "name": "Test Building",
        "code": f"BLD-{uuid4().hex[:8]}",
    }
    payload.update(overrides)

    return client.post(
        f"/api/v1/projects/{project_id}/buildings",
        json=payload,
    )


def create_section(client, project_id, parent_id, **overrides):
    payload = {
        "name": "Test Section",
        "node_type": "SECTION",
        "parent_building_id": parent_id,
        "code": f"SEC-{uuid4().hex[:8]}",
    }
    payload.update(overrides)

    return client.post(
        f"/api/v1/projects/{project_id}/buildings",
        json=payload,
    )


def change_lifecycle(client, project_id, building_id, status):
    return client.patch(
        f"/api/v1/projects/{project_id}/buildings/"
        f"{building_id}/lifecycle",
        json={"lifecycle_status": status},
    )


def test_create_and_get_building(client):
    project_id = create_project(client)

    response = create_building(client, project_id)

    assert response.status_code == 201
    assert response.json()["name"] == "Test Building"
    assert response.json()["node_type"] == "BUILDING"
    assert response.json()["lifecycle_status"] == "ACTIVE"

    building_id = response.json()["id"]

    detail = client.get(
        f"/api/v1/projects/{project_id}/buildings/{building_id}"
    )

    assert detail.status_code == 200
    assert detail.json()["id"] == building_id


def test_list_buildings(client):
    project_id = create_project(client)

    first = create_building(client, project_id)
    second = create_building(client, project_id)

    assert first.status_code == 201
    assert second.status_code == 201

    response = client.get(
        f"/api/v1/projects/{project_id}/buildings"
    )

    assert response.status_code == 200
    assert len(response.json()) == 2


def test_create_section_under_building(client):
    project_id = create_project(client)

    parent = create_building(client, project_id)
    assert parent.status_code == 201

    response = create_section(
        client,
        project_id,
        parent.json()["id"],
    )

    assert response.status_code == 201
    assert response.json()["node_type"] == "SECTION"
    assert response.json()["parent_building_id"] == parent.json()["id"]


def test_section_requires_parent(client):
    project_id = create_project(client)

    response = create_building(
        client,
        project_id,
        node_type="SECTION",
    )

    assert response.status_code == 422


def test_building_cannot_have_parent(client):
    project_id = create_project(client)

    parent = create_building(client, project_id)
    assert parent.status_code == 201

    response = create_building(
        client,
        project_id,
        parent_building_id=parent.json()["id"],
    )

    assert response.status_code == 422


def test_section_cannot_have_section_parent(client):
    project_id = create_project(client)

    parent = create_building(client, project_id)
    assert parent.status_code == 201

    section = create_section(
        client,
        project_id,
        parent.json()["id"],
    )
    assert section.status_code == 201

    response = create_section(
        client,
        project_id,
        section.json()["id"],
    )

    assert response.status_code == 422


def test_section_cannot_use_inactive_parent(client):
    project_id = create_project(client)

    parent = create_building(client, project_id)
    assert parent.status_code == 201

    parent_id = parent.json()["id"]

    inactive = change_lifecycle(
        client,
        project_id,
        parent_id,
        "INACTIVE",
    )
    assert inactive.status_code == 200

    response = create_section(client, project_id, parent_id)

    assert response.status_code == 422


def test_update_building_preserves_unsubmitted_fields(client):
    project_id = create_project(client)

    created = create_building(client, project_id)
    assert created.status_code == 201

    building_id = created.json()["id"]
    original_code = created.json()["code"]

    response = client.patch(
        f"/api/v1/projects/{project_id}/buildings/{building_id}",
        json={"name": "Updated Building"},
    )

    assert response.status_code == 200
    assert response.json()["name"] == "Updated Building"
    assert response.json()["code"] == original_code


def test_duplicate_building_code_is_rejected_within_project(client):
    project_id = create_project(client)
    code = f"BLD-{uuid4().hex[:8]}"

    first = create_building(client, project_id, code=code)
    second = create_building(client, project_id, code=code)

    assert first.status_code == 201
    assert second.status_code == 409


def test_same_building_code_allowed_in_different_projects(client):
    first_project = create_project(client)
    second_project = create_project(client)
    code = f"BLD-{uuid4().hex[:8]}"

    first = create_building(client, first_project, code=code)
    second = create_building(client, second_project, code=code)

    assert first.status_code == 201
    assert second.status_code == 201


def test_building_from_another_project_is_not_accessible(client):
    first_project = create_project(client)
    second_project = create_project(client)

    building = create_building(client, first_project)
    assert building.status_code == 201

    response = client.get(
        f"/api/v1/projects/{second_project}/buildings/"
        f"{building.json()['id']}"
    )

    assert response.status_code == 404


def test_building_with_active_section_cannot_be_deactivated(client):
    project_id = create_project(client)

    parent = create_building(client, project_id)
    assert parent.status_code == 201

    section = create_section(
        client,
        project_id,
        parent.json()["id"],
    )
    assert section.status_code == 201

    response = change_lifecycle(
        client,
        project_id,
        parent.json()["id"],
        "INACTIVE",
    )

    assert response.status_code == 422


def test_building_with_active_section_cannot_be_retired(client):
    project_id = create_project(client)

    parent = create_building(client, project_id)
    assert parent.status_code == 201

    section = create_section(
        client,
        project_id,
        parent.json()["id"],
    )
    assert section.status_code == 201

    response = change_lifecycle(
        client,
        project_id,
        parent.json()["id"],
        "RETIRED",
    )

    assert response.status_code == 422


def test_inactive_section_cannot_be_activated_under_inactive_parent(client):
    project_id = create_project(client)

    parent = create_building(client, project_id)
    assert parent.status_code == 201

    parent_id = parent.json()["id"]

    section = create_section(client, project_id, parent_id)
    assert section.status_code == 201

    section_id = section.json()["id"]

    inactive_section = change_lifecycle(
        client,
        project_id,
        section_id,
        "INACTIVE",
    )
    assert inactive_section.status_code == 200

    inactive_parent = change_lifecycle(
        client,
        project_id,
        parent_id,
        "INACTIVE",
    )
    assert inactive_parent.status_code == 200

    response = change_lifecycle(
        client,
        project_id,
        section_id,
        "ACTIVE",
    )

    assert response.status_code == 422


def test_archived_project_allows_building_reads_but_rejects_writes(client, db_session):
    project_id = create_project(client)

    building = create_building(client, project_id)
    assert building.status_code == 201

    project = db_session.get(Project, project_id)
    project.record_status = "ARCHIVED"
    db_session.commit()

    read_response = client.get(
        f"/api/v1/projects/{project_id}/buildings"
    )

    write_response = create_building(client, project_id)

    assert read_response.status_code == 200
    assert write_response.status_code == 409


def test_empty_building_update_returns_422(client):
    project_id = create_project(client)

    building = create_building(client, project_id)
    assert building.status_code == 201

    response = client.patch(
        f"/api/v1/projects/{project_id}/buildings/"
        f"{building.json()['id']}",
        json={},
    )

    assert response.status_code == 422


def test_building_lifecycle_status_can_be_changed(client):
    project_id = create_project(client)

    building = create_building(client, project_id)
    assert building.status_code == 201

    response = change_lifecycle(
        client,
        project_id,
        building.json()["id"],
        "INACTIVE",
    )

    assert response.status_code == 200
    assert response.json()["lifecycle_status"] == "INACTIVE"


def test_invalid_building_data_returns_422(client):
    project_id = create_project(client)

    response = create_building(
        client,
        project_id,
        name="   ",
    )

    assert response.status_code == 422


def test_building_cannot_be_updated_with_node_type(client):
    project_id = create_project(client)

    building = create_building(client, project_id)
    assert building.status_code == 201

    response = client.patch(
        f"/api/v1/projects/{project_id}/buildings/"
        f"{building.json()['id']}",
        json={"node_type": "SECTION"},
    )

    assert response.status_code == 422

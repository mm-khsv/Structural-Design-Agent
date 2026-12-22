from datetime import date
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


def create_project_type(client, code=None, is_active=True):
    response = client.post(
        "/api/v1/project-types",
        json={
            "code": code or f"TYPE-{uuid4().hex[:8]}",
            "name": "Residential",
        },
    )
    assert response.status_code == 201

    project_type = response.json()

    if not is_active:
        update_response = client.patch(
            f"/api/v1/project-types/{project_type['id']}",
            json={"is_active": False},
        )
        assert update_response.status_code == 200
        project_type = update_response.json()

    return project_type


def test_create_and_get_project_type(client):
    created = client.post(
        "/api/v1/project-types",
        json={
            "code": "RESIDENTIAL",
            "name": "Residential",
            "description": "Residential buildings",
        },
    )

    assert created.status_code == 201
    project_type_id = created.json()["id"]

    retrieved = client.get(
        f"/api/v1/project-types/{project_type_id}"
    )

    assert retrieved.status_code == 200
    assert retrieved.json()["code"] == "RESIDENTIAL"


def test_list_project_types(client):
    create_project_type(client)

    response = client.get(
        "/api/v1/project-types",
        params={"active_only": True},
    )

    assert response.status_code == 200
    assert len(response.json()) == 1


def test_create_project_and_generate_code(client):
    project_type = create_project_type(client)

    response = client.post(
        "/api/v1/projects",
        json={
            "name": "Residential Tower",
            "project_type_id": project_type["id"],
        },
    )

    assert response.status_code == 201
    project = response.json()

    assert project["name"] == "Residential Tower"
    assert project["project_code"].startswith(
        f"FRZ-{date.today().year}-"
    )
    assert project["project_status"] == "PLANNED"
    assert project["record_status"] == "DRAFT"


def test_list_projects(client):
    project_type = create_project_type(client)

    created = client.post(
        "/api/v1/projects",
        json={
            "name": "Project One",
            "project_type_id": project_type["id"],
        },
    )
    assert created.status_code == 201

    response = client.get(
        "/api/v1/projects",
        params={"skip": 0, "limit": 10},
    )

    assert response.status_code == 200
    assert len(response.json()) == 1


def test_get_nonexistent_project_returns_404(client):
    response = client.get(f"/api/v1/projects/{uuid4()}")

    assert response.status_code == 404


def test_create_project_with_inactive_type_returns_409(client):
    project_type = create_project_type(client, is_active=False)

    response = client.post(
        "/api/v1/projects",
        json={
            "name": "Rejected Project",
            "project_type_id": project_type["id"],
        },
    )

    assert response.status_code == 409


def test_invalid_project_data_returns_422(client):
    project_type = create_project_type(client)

    response = client.post(
        "/api/v1/projects",
        json={
            "name": "Invalid Project",
            "project_type_id": project_type["id"],
            "start_date": "2026-12-20",
            "expected_end_date": "2026-12-10",
        },
    )

    assert response.status_code == 422


def test_archived_project_cannot_be_updated(client, db_session):
    project_type = create_project_type(client)

    created = client.post(
        "/api/v1/projects",
        json={
            "name": "Archived Project",
            "project_type_id": project_type["id"],
        },
    )
    assert created.status_code == 201

    project_id = created.json()["id"]
    project = db_session.get(Project, project_id)
    project.record_status = "ARCHIVED"
    db_session.flush()

    response = client.patch(
        f"/api/v1/projects/{project_id}",
        json={"name": "Modified Name"},
    )

    assert response.status_code == 409

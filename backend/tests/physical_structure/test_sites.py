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
            "code": f"SITE-{uuid4().hex[:8]}",
            "name": "Site Test Type",
        },
    )
    assert project_type.status_code == 201

    project = client.post(
        "/api/v1/projects",
        json={
            "name": "Site Test Project",
            "project_type_id": project_type.json()["id"],
        },
    )
    assert project.status_code == 201

    return project.json()["id"]


def create_site(client, project_id, **overrides):
    payload = {
        "name": "Test Site",
        "code": f"SITE-{uuid4().hex[:8]}",
    }
    payload.update(overrides)

    return client.post(
        f"/api/v1/projects/{project_id}/sites",
        json=payload,
    )


def test_create_and_get_site(client):
    project_id = create_project(client)

    response = create_site(
        client,
        project_id,
        name="Main Site",
        code="MAIN",
        description="Primary project site",
    )

    assert response.status_code == 201

    site = response.json()
    assert site["name"] == "Main Site"
    assert site["code"] == "MAIN"
    assert site["description"] == "Primary project site"
    assert site["project_id"] == project_id
    assert site["lifecycle_status"] == "ACTIVE"

    site_response = client.get(
        f"/api/v1/projects/{project_id}/sites/{site['id']}"
    )

    assert site_response.status_code == 200
    assert site_response.json()["id"] == site["id"]


def test_list_sites(client):
    project_id = create_project(client)

    first = create_site(
        client, project_id, name="Site One", code="SITE-1"
    )
    second = create_site(
        client, project_id, name="Site Two", code="SITE-2"
    )

    assert first.status_code == 201
    assert second.status_code == 201

    response = client.get(
        f"/api/v1/projects/{project_id}/sites"
    )

    assert response.status_code == 200
    assert len(response.json()) == 2


def test_update_site_preserves_unsubmitted_fields(client):
    project_id = create_project(client)

    created = create_site(
        client,
        project_id,
        name="Original Name",
        code="ORIGINAL",
        description="Original description",
    )
    assert created.status_code == 201

    site_id = created.json()["id"]

    response = client.patch(
        f"/api/v1/projects/{project_id}/sites/{site_id}",
        json={"name": "Updated Name"},
    )

    assert response.status_code == 200

    updated = response.json()
    assert updated["name"] == "Updated Name"
    assert updated["code"] == "ORIGINAL"
    assert updated["description"] == "Original description"


def test_update_site_allows_clearing_optional_fields(client):
    project_id = create_project(client)

    created = create_site(
        client,
        project_id,
        name="Site With Optional Data",
        code="OPTIONAL",
        description="Description",
    )
    assert created.status_code == 201

    site_id = created.json()["id"]

    response = client.patch(
        f"/api/v1/projects/{project_id}/sites/{site_id}",
        json={"code": None, "description": None},
    )

    assert response.status_code == 200
    assert response.json()["code"] is None
    assert response.json()["description"] is None


def test_site_lifecycle_status_can_be_changed(client):
    project_id = create_project(client)

    created = create_site(client, project_id)
    assert created.status_code == 201

    site_id = created.json()["id"]

    response = client.patch(
        f"/api/v1/projects/{project_id}/sites/{site_id}/lifecycle",
        json={"lifecycle_status": "INACTIVE"},
    )

    assert response.status_code == 200
    assert response.json()["lifecycle_status"] == "INACTIVE"


def test_duplicate_site_code_is_rejected_within_project(client):
    project_id = create_project(client)

    first = create_site(
        client, project_id, name="First Site", code="DUPLICATE"
    )
    assert first.status_code == 201

    second = create_site(
        client, project_id, name="Second Site", code="DUPLICATE"
    )

    assert second.status_code == 409


def test_same_site_code_is_allowed_in_different_projects(client):
    first_project_id = create_project(client)
    second_project_id = create_project(client)

    first = create_site(
        client, first_project_id, name="First Site", code="SHARED"
    )
    second = create_site(
        client, second_project_id, name="Second Site", code="SHARED"
    )

    assert first.status_code == 201
    assert second.status_code == 201


def test_site_from_another_project_is_not_accessible(client):
    first_project_id = create_project(client)
    second_project_id = create_project(client)

    created = create_site(client, first_project_id)
    assert created.status_code == 201

    site_id = created.json()["id"]

    response = client.get(
        f"/api/v1/projects/{second_project_id}/sites/{site_id}"
    )

    assert response.status_code == 404


def test_nonexistent_project_returns_404_for_site_reads(client):
    project_id = uuid4()

    response = client.get(
        f"/api/v1/projects/{project_id}/sites"
    )

    assert response.status_code == 404


def test_archived_project_allows_reads_but_rejects_site_creation(
    client, db_session
):
    project_id = create_project(client)

    project = db_session.get(Project, project_id)
    assert project is not None

    project.record_status = "ARCHIVED"
    db_session.flush()

    read_response = client.get(
        f"/api/v1/projects/{project_id}/sites"
    )
    assert read_response.status_code == 200

    create_response = create_site(
        client, project_id, name="Blocked Site"
    )
    assert create_response.status_code == 409


@pytest.mark.parametrize(
    "payload",
    [
        {"name": ""},
        {"name": "   "},
        {"name": "Valid Name", "code": "X" * 51},
    ],
)
def test_invalid_site_data_returns_422(client, payload):
    project_id = create_project(client)

    response = client.post(
        f"/api/v1/projects/{project_id}/sites",
        json=payload,
    )

    assert response.status_code == 422


def test_empty_site_update_returns_422(client):
    project_id = create_project(client)

    created = create_site(client, project_id)
    assert created.status_code == 201

    site_id = created.json()["id"]

    response = client.patch(
        f"/api/v1/projects/{project_id}/sites/{site_id}",
        json={},
    )

    assert response.status_code == 422
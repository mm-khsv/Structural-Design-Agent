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
            "code": f"REG-{uuid4().hex[:8]}",
            "name": "Registry Test Type",
        },
    )
    assert project_type.status_code == 201

    project = client.post(
        "/api/v1/projects",
        json={
            "name": "Registry Test Project",
            "project_type_id": project_type.json()["id"],
        },
    )
    assert project.status_code == 201
    return project.json()["id"]


def test_registry_party_role_contact_identifier_lifecycle(client):
    project_id = create_project(client)

    # Party
    response = client.post(
        f"/api/v1/projects/{project_id}/parties",
        json={"party_type": "ORGANIZATION", "name": "Client Company"},
    )
    assert response.status_code == 201
    party_id = response.json()["id"]

    response = client.get(f"/api/v1/projects/{project_id}/parties")
    assert response.status_code == 200
    assert len(response.json()) == 1

    response = client.patch(
        f"/api/v1/projects/{project_id}/parties/{party_id}",
        json={"name": "Updated Client Company"},
    )
    assert response.status_code == 200
    assert response.json()["name"] == "Updated Client Company"

    # Role
    response = client.post(
        f"/api/v1/projects/{project_id}/parties/{party_id}/roles",
        json={"role_code": "CLIENT", "is_primary": True},
    )
    assert response.status_code == 201
    role_id = response.json()["id"]

    response = client.get(
        f"/api/v1/projects/{project_id}/parties/{party_id}/roles"
    )
    assert response.status_code == 200
    assert len(response.json()) == 1

    response = client.delete(
        f"/api/v1/projects/{project_id}/parties/{party_id}/roles/{role_id}"
    )
    assert response.status_code == 204

    # Contact
    response = client.post(
        f"/api/v1/projects/{project_id}/parties/{party_id}/contacts",
        json={
            "full_name": "Test Contact",
            "email": "contact@example.com",
            "is_primary": True,
        },
    )
    assert response.status_code == 201
    contact_id = response.json()["id"]

    response = client.get(
        f"/api/v1/projects/{project_id}/parties/{party_id}/contacts"
    )
    assert response.status_code == 200
    assert len(response.json()) == 1

    response = client.patch(
        f"/api/v1/projects/{project_id}/parties/{party_id}/contacts/{contact_id}",
        json={"job_title": "Project Manager"},
    )
    assert response.status_code == 200
    assert response.json()["job_title"] == "Project Manager"

    response = client.delete(
        f"/api/v1/projects/{project_id}/parties/{party_id}/contacts/{contact_id}"
    )
    assert response.status_code == 204

    # External identifier
    response = client.post(
        f"/api/v1/projects/{project_id}/identifiers",
        json={
            "identifier_type": "MUNICIPAL",
            "identifier_value": "MUN-2026-001",
            "issuing_authority": "City",
        },
    )
    assert response.status_code == 201
    identifier_id = response.json()["id"]

    response = client.get(
        f"/api/v1/projects/{project_id}/identifiers"
    )
    assert response.status_code == 200
    assert len(response.json()) == 1

    response = client.delete(
        f"/api/v1/projects/{project_id}/identifiers/{identifier_id}"
    )
    assert response.status_code == 204


def test_primary_role_moves_to_new_party(client):
    project_id = create_project(client)

    party_ids = []
    for name in ("Client A", "Client B"):
        response = client.post(
            f"/api/v1/projects/{project_id}/parties",
            json={"party_type": "ORGANIZATION", "name": name},
        )
        assert response.status_code == 201
        party_ids.append(response.json()["id"])

    for party_id in party_ids:
        response = client.post(
            f"/api/v1/projects/{project_id}/parties/{party_id}/roles",
            json={"role_code": "CLIENT", "is_primary": True},
        )
        assert response.status_code == 201

    primary_roles = []
    for party_id in party_ids:
        response = client.get(
            f"/api/v1/projects/{project_id}/parties/{party_id}/roles"
        )
        assert response.status_code == 200
        primary_roles.extend(
            role for role in response.json() if role["is_primary"]
        )

    assert len(primary_roles) == 1
    assert primary_roles[0]["project_party_id"] == party_ids[1]


def test_primary_contact_moves_to_new_contact(client):
    project_id = create_project(client)
    party = client.post(
        f"/api/v1/projects/{project_id}/parties",
        json={"party_type": "PERSON", "name": "Contact Owner"},
    )
    assert party.status_code == 201
    party_id = party.json()["id"]

    contact_ids = []
    for name in ("Contact A", "Contact B"):
        response = client.post(
            f"/api/v1/projects/{project_id}/parties/{party_id}/contacts",
            json={"full_name": name, "is_primary": True},
        )
        assert response.status_code == 201
        contact_ids.append(response.json()["id"])

    response = client.get(
        f"/api/v1/projects/{project_id}/parties/{party_id}/contacts"
    )
    assert response.status_code == 200
    primary_contacts = [
        contact for contact in response.json() if contact["is_primary"]
    ]
    assert len(primary_contacts) == 1
    assert primary_contacts[0]["id"] == contact_ids[1]


def test_archived_project_allows_reads_but_rejects_writes(
    client, db_session
):
    project_id = create_project(client)
    project = db_session.get(Project, project_id)
    project.record_status = "ARCHIVED"
    db_session.flush()

    parties = client.get(f"/api/v1/projects/{project_id}/parties")
    identifiers = client.get(
        f"/api/v1/projects/{project_id}/identifiers"
    )
    assert parties.status_code == 200
    assert identifiers.status_code == 200

    create_party = client.post(
        f"/api/v1/projects/{project_id}/parties",
        json={"party_type": "PERSON", "name": "Blocked Party"},
    )
    create_identifier = client.post(
        f"/api/v1/projects/{project_id}/identifiers",
        json={
            "identifier_type": "TEST",
            "identifier_value": "BLOCKED-001",
        },
    )
    assert create_party.status_code == 409
    assert create_identifier.status_code == 409


def test_invalid_party_type_returns_422(client):
    project_id = create_project(client)
    response = client.post(
        f"/api/v1/projects/{project_id}/parties",
        json={"party_type": "INVALID", "name": "Invalid Party"},
    )
    assert response.status_code == 422


def test_nonexistent_project_returns_404_for_registry_reads(client):
    project_id = uuid4()
    response = client.get(f"/api/v1/projects/{project_id}/parties")
    assert response.status_code == 404

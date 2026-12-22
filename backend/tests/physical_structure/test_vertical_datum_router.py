from decimal import Decimal
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient

from app.db.session import get_db
from app.main import app
from app.modules.physical_structure.models import (
    Building,
    Level,
    LevelElevation,
)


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
            "code": f"DATUM-{uuid4().hex[:8]}",
            "name": "Vertical Datum Test Type",
        },
    )
    assert project_type.status_code == 201

    project = client.post(
        "/api/v1/projects",
        json={
            "name": "Vertical Datum Test Project",
            "project_type_id": project_type.json()["id"],
        },
    )
    assert project.status_code == 201

    return project.json()["id"]


def create_vertical_datum(client, project_id, **overrides):
    payload = {
        "code": f"VD-{uuid4().hex[:8]}",
        "name": "Project Vertical Datum",
        "datum_type": "PROJECT_LOCAL",
    }
    payload.update(overrides)

    return client.post(
        f"/api/v1/projects/{project_id}/vertical-datums",
        json=payload,
    )


def test_create_and_get_vertical_datum(client):
    project_id = create_project(client)

    created = create_vertical_datum(
        client,
        project_id,
        code="LOCAL-01",
        name="Project Local Datum",
        datum_type="PROJECT_LOCAL",
        external_reference="LOCAL-REFERENCE-01",
        description="Primary project vertical reference",
    )

    assert created.status_code == 201

    datum = created.json()

    assert datum["project_id"] == project_id
    assert datum["code"] == "LOCAL-01"
    assert datum["name"] == "Project Local Datum"
    assert datum["datum_type"] == "PROJECT_LOCAL"
    assert datum["external_reference"] == "LOCAL-REFERENCE-01"
    assert datum["description"] == "Primary project vertical reference"
    assert datum["id"]
    assert datum["created_at"]
    assert datum["updated_at"]

    retrieved = client.get(
        f"/api/v1/projects/{project_id}/vertical-datums/{datum['id']}"
    )

    assert retrieved.status_code == 200
    assert retrieved.json()["id"] == datum["id"]


def test_create_vertical_datum_normalizes_strings(client):
    project_id = create_project(client)

    response = create_vertical_datum(
        client,
        project_id,
        code="  LOCAL-02  ",
        name="  Survey Datum  ",
        datum_type="  survey_reference  ",
    )

    assert response.status_code == 201

    datum = response.json()
    assert datum["code"] == "LOCAL-02"
    assert datum["name"] == "Survey Datum"
    assert datum["datum_type"] == "SURVEY_REFERENCE"


def test_list_vertical_datums(client):
    project_id = create_project(client)

    first = create_vertical_datum(
        client,
        project_id,
        code="DATUM-A",
        name="Datum A",
    )
    second = create_vertical_datum(
        client,
        project_id,
        code="DATUM-B",
        name="Datum B",
        datum_type="SURVEY_REFERENCE",
    )

    assert first.status_code == 201
    assert second.status_code == 201

    response = client.get(f"/api/v1/projects/{project_id}/vertical-datums")

    assert response.status_code == 200

    datums = response.json()
    assert len(datums) == 2
    assert {item["code"] for item in datums} == {
        "DATUM-A",
        "DATUM-B",
    }


def test_vertical_datum_from_another_project_is_not_accessible(client):
    first_project_id = create_project(client)
    second_project_id = create_project(client)

    created = create_vertical_datum(
        client,
        first_project_id,
        code="PRIVATE-DATUM",
        name="Private Datum",
    )
    assert created.status_code == 201

    datum_id = created.json()["id"]

    response = client.get(
        f"/api/v1/projects/{second_project_id}/vertical-datums/{datum_id}"
    )

    assert response.status_code == 404


def test_duplicate_vertical_datum_code_is_rejected_within_project(client):
    project_id = create_project(client)

    first = create_vertical_datum(
        client,
        project_id,
        code="DUPLICATE",
        name="First Datum",
    )
    assert first.status_code == 201

    second = create_vertical_datum(
        client,
        project_id,
        code="DUPLICATE",
        name="Second Datum",
    )

    assert second.status_code == 409


def test_same_vertical_datum_code_is_allowed_in_different_projects(client):
    first_project_id = create_project(client)
    second_project_id = create_project(client)

    first = create_vertical_datum(
        client,
        first_project_id,
        code="SHARED-CODE",
        name="First Project Datum",
    )
    second = create_vertical_datum(
        client,
        second_project_id,
        code="SHARED-CODE",
        name="Second Project Datum",
    )

    assert first.status_code == 201
    assert second.status_code == 201


def test_invalid_vertical_datum_type_is_rejected(client):
    project_id = create_project(client)

    response = create_vertical_datum(
        client,
        project_id,
        datum_type="INVALID_TYPE",
    )

    assert response.status_code == 422


def test_empty_vertical_datum_code_is_rejected(client):
    project_id = create_project(client)

    response = create_vertical_datum(
        client,
        project_id,
        code="   ",
    )

    assert response.status_code == 422


def test_list_vertical_datums_does_not_include_other_projects(client):
    first_project_id = create_project(client)
    second_project_id = create_project(client)

    first = create_vertical_datum(
        client,
        first_project_id,
        code="FIRST",
        name="First Datum",
    )
    second = create_vertical_datum(
        client,
        second_project_id,
        code="SECOND",
        name="Second Datum",
    )

    assert first.status_code == 201
    assert second.status_code == 201

    response = client.get(f"/api/v1/projects/{first_project_id}/vertical-datums")

    assert response.status_code == 200
    assert len(response.json()) == 1
    assert response.json()[0]["code"] == "FIRST"


def attach_datum_to_level(db_session, project_id, datum_id):
    building = Building(
        project_id=UUID(project_id),
        name="Datum Test Building",
        node_type="BUILDING",
        lifecycle_status="ACTIVE",
    )
    db_session.add(building)
    db_session.flush()

    level = Level(
        building_id=building.id,
        name="Datum Test Level",
        level_type="GROUND",
        composition_type="ELEMENT",
        lifecycle_status="ACTIVE",
    )
    db_session.add(level)
    db_session.flush()

    elevation = LevelElevation(
        level_id=level.id,
        vertical_datum_id=UUID(datum_id),
        elevation_type="SSL",
        reference_type="ABSOLUTE",
        value=Decimal("0.0000"),
        unit="m",
    )
    db_session.add(elevation)
    db_session.flush()

    return level


def test_patch_vertical_datum_updates_unreferenced_datum(client):
    project_id = create_project(client)

    created = create_vertical_datum(
        client,
        project_id,
        code="ORIGINAL-CODE",
        name="Original Name",
    )
    assert created.status_code == 201

    datum_id = created.json()["id"]

    response = client.patch(
        f"/api/v1/projects/{project_id}/vertical-datums/{datum_id}",
        json={
            "code": "UPDATED-CODE",
            "name": "Updated Name",
            "datum_type": "SURVEY_REFERENCE",
            "external_reference": "SURVEY-001",
            "description": "Updated through API",
        },
    )

    assert response.status_code == 200
    assert response.json()["code"] == "UPDATED-CODE"
    assert response.json()["name"] == "Updated Name"
    assert response.json()["datum_type"] == "SURVEY_REFERENCE"
    assert response.json()["external_reference"] == "SURVEY-001"
    assert response.json()["description"] == "Updated through API"


def test_patch_vertical_datum_allows_name_change_when_referenced(
    client,
    db_session,
):
    project_id = create_project(client)

    created = create_vertical_datum(
        client,
        project_id,
        code="REFERENCED-DATUM",
        name="Original Name",
    )
    assert created.status_code == 201

    datum_id = created.json()["id"]

    attach_datum_to_level(db_session, project_id, datum_id)

    response = client.patch(
        f"/api/v1/projects/{project_id}/vertical-datums/{datum_id}",
        json={
            "name": "Updated Referenced Datum",
            "description": "Name change is allowed",
        },
    )

    assert response.status_code == 200
    assert response.json()["name"] == "Updated Referenced Datum"
    assert response.json()["description"] == "Name change is allowed"
    assert response.json()["code"] == "REFERENCED-DATUM"


def test_patch_vertical_datum_rejects_reference_change_when_used(
    client,
    db_session,
):
    project_id = create_project(client)

    created = create_vertical_datum(
        client,
        project_id,
        code="PROTECTED-DATUM",
        name="Protected Datum",
    )
    assert created.status_code == 201

    datum_id = created.json()["id"]

    attach_datum_to_level(db_session, project_id, datum_id)

    response = client.patch(
        f"/api/v1/projects/{project_id}/vertical-datums/{datum_id}",
        json={"code": "CHANGED-CODE"},
    )

    assert response.status_code == 422


def test_patch_vertical_datum_rejects_duplicate_code(client):
    project_id = create_project(client)

    first = create_vertical_datum(
        client,
        project_id,
        code="EXISTING-CODE",
    )
    second = create_vertical_datum(
        client,
        project_id,
        code="SECOND-CODE",
    )

    assert first.status_code == 201
    assert second.status_code == 201

    response = client.patch(
        f"/api/v1/projects/{project_id}/vertical-datums/{second.json()['id']}",
        json={"code": "EXISTING-CODE"},
    )

    assert response.status_code == 409


def test_patch_vertical_datum_from_another_project_returns_404(client):
    first_project_id = create_project(client)
    second_project_id = create_project(client)

    created = create_vertical_datum(
        client,
        first_project_id,
        code="PRIVATE-DATUM",
    )
    assert created.status_code == 201

    response = client.patch(
        f"/api/v1/projects/{second_project_id}/vertical-datums/{created.json()['id']}",
        json={"name": "Unauthorized"},
    )

    assert response.status_code == 404


@pytest.mark.parametrize(
    "payload",
    [
        {"code": None},
        {"name": None},
        {"datum_type": None},
        {},
    ],
)
def test_patch_vertical_datum_rejects_invalid_payload(client, payload):
    project_id = create_project(client)

    created = create_vertical_datum(client, project_id)
    assert created.status_code == 201

    response = client.patch(
        f"/api/v1/projects/{project_id}/vertical-datums/{created.json()['id']}",
        json=payload,
    )

    assert response.status_code == 422

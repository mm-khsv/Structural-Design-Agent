from decimal import Decimal
from uuid import uuid4

import pytest

from app.modules.physical_structure import service
from app.modules.physical_structure.models import (
    Building,
    Level,
    LevelElevation,
)
from app.modules.projects.models import Project, ProjectType


@pytest.fixture
def project_and_level(db_session):
    project_type = ProjectType(
        code=f"VD-{uuid4().hex[:8]}",
        name="Vertical Datum Test Type",
    )
    db_session.add(project_type)
    db_session.flush()

    project = Project(
        project_code=f"PRJ-{uuid4().hex[:8]}",
        name="Vertical Datum Test Project",
        project_type_id=project_type.id,
        record_status="ACTIVE",
    )
    db_session.add(project)
    db_session.flush()

    building = Building(
        project_id=project.id,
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

    return project, level


def create_datum(db_session, project_id, **overrides):
    payload = {
        "code": f"VD-{uuid4().hex[:8]}",
        "name": "Original Datum",
        "datum_type": "PROJECT_LOCAL",
    }
    payload.update(overrides)

    return service.create_vertical_datum(
        db_session,
        project_id,
        **payload,
    )


def add_elevation(db_session, level_id, datum_id):
    elevation = LevelElevation(
        level_id=level_id,
        vertical_datum_id=datum_id,
        elevation_type="SSL",
        reference_type="ABSOLUTE",
        value=Decimal("0.0000"),
        unit="m",
    )
    db_session.add(elevation)
    db_session.flush()
    return elevation


def test_update_referenced_datum_allows_name_and_description(
    db_session,
    project_and_level,
):
    project, level = project_and_level

    datum = create_datum(db_session, project.id)
    add_elevation(db_session, level.id, datum.id)

    updated = service.update_vertical_datum(
        db_session,
        project.id,
        datum.id,
        updates={
            "name": "Updated Datum",
            "description": "Updated description",
        },
    )

    assert updated.name == "Updated Datum"
    assert updated.description == "Updated description"
    assert updated.code == datum.code
    assert updated.datum_type == "PROJECT_LOCAL"


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("code", "CHANGED-CODE"),
        ("datum_type", "SURVEY_REFERENCE"),
        ("external_reference", "NEW-REFERENCE"),
    ],
)
def test_update_referenced_datum_rejects_reference_changes(
    db_session,
    project_and_level,
    field,
    value,
):
    project, level = project_and_level

    datum = create_datum(
        db_session,
        project.id,
        external_reference="ORIGINAL-REFERENCE",
    )
    add_elevation(db_session, level.id, datum.id)

    with pytest.raises(
        service.InvalidPhysicalStructureDataError
    ):
        service.update_vertical_datum(
            db_session,
            project.id,
            datum.id,
            updates={field: value},
        )

    db_session.refresh(datum)
    assert getattr(datum, field) != value


def test_update_unreferenced_datum_allows_reference_changes(
    db_session,
    project_and_level,
):
    project, _ = project_and_level

    datum = create_datum(db_session, project.id)

    updated = service.update_vertical_datum(
        db_session,
        project.id,
        datum.id,
        updates={
            "code": "UPDATED-CODE",
            "name": "Updated Datum",
            "datum_type": "SURVEY_REFERENCE",
            "external_reference": "SURVEY-REF-01",
            "description": "Updated description",
        },
    )

    assert updated.code == "UPDATED-CODE"
    assert updated.name == "Updated Datum"
    assert updated.datum_type == "SURVEY_REFERENCE"
    assert updated.external_reference == "SURVEY-REF-01"
    assert updated.description == "Updated description"


def test_update_rejects_duplicate_code_within_project(
    db_session,
    project_and_level,
):
    project, _ = project_and_level

    first = create_datum(
        db_session,
        project.id,
        code="DUPLICATE-CODE",
    )
    second = create_datum(db_session, project.id)

    with pytest.raises(service.VerticalDatumDataConflictError):
        service.update_vertical_datum(
            db_session,
            project.id,
            second.id,
            updates={"code": first.code},
        )


def test_update_datum_from_another_project_is_rejected(
    db_session,
    project_and_level,
):
    first_project, _ = project_and_level

    second_type = ProjectType(
        code=f"VD-{uuid4().hex[:8]}",
        name="Second Project Type",
    )
    db_session.add(second_type)
    db_session.flush()

    second_project = Project(
        project_code=f"PRJ-{uuid4().hex[:8]}",
        name="Second Project",
        project_type_id=second_type.id,
        record_status="ACTIVE",
    )
    db_session.add(second_project)
    db_session.flush()

    datum = create_datum(db_session, first_project.id)

    with pytest.raises(service.VerticalDatumNotFoundError):
        service.update_vertical_datum(
            db_session,
            second_project.id,
            datum.id,
            updates={"name": "Unauthorized Update"},
        )

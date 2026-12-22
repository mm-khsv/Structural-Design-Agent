from decimal import Decimal
from uuid import uuid4

import pytest

from app.modules.physical_structure import service
from app.modules.physical_structure.models import Building, Level
from app.modules.projects.models import Project, ProjectType


@pytest.fixture
def project_building_level(db_session):
    project_type = ProjectType(
        code=f"ELE-{uuid4().hex[:8]}",
        name="Elevation Test Type",
    )
    db_session.add(project_type)
    db_session.flush()

    project = Project(
        project_code=f"ELE-{uuid4().hex[:8]}",
        name="Elevation Test Project",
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

    return project, building, level


def create_datum(db_session, project_id):
    return service.create_vertical_datum(
        db_session,
        project_id,
        code=f"VD-{uuid4().hex[:8]}",
        name="Project Datum",
    )


def create_elevation(
    db_session,
    project,
    building,
    level,
    **overrides,
):
    payload = {
        "elevation_type": "SSL",
        "reference_type": "RELATIVE",
        "value": Decimal("0.0000"),
        "unit": "m",
    }
    payload.update(overrides)

    return service.create_level_elevation(
        db_session,
        project.id,
        building.id,
        level.id,
        **payload,
    )


def test_create_absolute_elevation_with_project_datum(
    db_session,
    project_building_level,
):
    project, building, level = project_building_level
    datum = create_datum(db_session, project.id)

    elevation = create_elevation(
        db_session,
        project,
        building,
        level,
        reference_type="ABSOLUTE",
        vertical_datum_id=datum.id,
        value=Decimal("125.4500"),
    )

    assert elevation.id is not None
    assert elevation.level_id == level.id
    assert elevation.vertical_datum_id == datum.id
    assert elevation.reference_type == "ABSOLUTE"
    assert elevation.value == Decimal("125.4500")


def test_absolute_elevation_requires_datum(
    db_session,
    project_building_level,
):
    project, building, level = project_building_level

    with pytest.raises(service.InvalidPhysicalStructureDataError):
        create_elevation(
            db_session,
            project,
            building,
            level,
            reference_type="ABSOLUTE",
        )


def test_elevation_rejects_datum_from_another_project(
    db_session,
    project_building_level,
):
    project, building, level = project_building_level

    other_type = ProjectType(
        code=f"ELE-{uuid4().hex[:8]}",
        name="Other Project Type",
    )
    db_session.add(other_type)
    db_session.flush()

    other_project = Project(
        project_code=f"ELE-{uuid4().hex[:8]}",
        name="Other Project",
        project_type_id=other_type.id,
        record_status="ACTIVE",
    )
    db_session.add(other_project)
    db_session.flush()

    foreign_datum = create_datum(db_session, other_project.id)

    with pytest.raises(service.VerticalDatumNotFoundError):
        create_elevation(
            db_session,
            project,
            building,
            level,
            reference_type="ABSOLUTE",
            vertical_datum_id=foreign_datum.id,
        )


def test_multiple_elevations_of_same_type_are_allowed(
    db_session,
    project_building_level,
):
    project, building, level = project_building_level

    first = create_elevation(
        db_session,
        project,
        building,
        level,
        context_code="ZONE-A",
        value=Decimal("0.0000"),
    )
    second = create_elevation(
        db_session,
        project,
        building,
        level,
        context_code="ZONE-B",
        value=Decimal("0.1500"),
    )

    assert first.id != second.id
    assert first.elevation_type == second.elevation_type

    results = service.list_level_elevations(
        db_session,
        project.id,
        building.id,
        level.id,
    )

    assert len(results) == 2
    assert {item.context_code for item in results} == {
        "ZONE-A",
        "ZONE-B",
    }


def test_list_elevations_returns_only_requested_level(
    db_session,
    project_building_level,
):
    project, building, level = project_building_level

    create_elevation(db_session, project, building, level)
    results = service.list_level_elevations(
        db_session,
        project.id,
        building.id,
        level.id,
    )

    assert len(results) == 1
    assert results[0].level_id == level.id


def test_update_elevation_value(
    db_session,
    project_building_level,
):
    project, building, level = project_building_level

    elevation = create_elevation(
        db_session,
        project,
        building,
        level,
    )

    updated = service.update_level_elevation(
        db_session,
        project.id,
        building.id,
        level.id,
        elevation.id,
        updates={"value": Decimal("3.2500")},
    )

    assert updated.value == Decimal("3.2500")


def test_update_to_absolute_without_datum_is_rejected(
    db_session,
    project_building_level,
):
    project, building, level = project_building_level

    elevation = create_elevation(
        db_session,
        project,
        building,
        level,
    )

    with pytest.raises(service.InvalidPhysicalStructureDataError):
        service.update_level_elevation(
            db_session,
            project.id,
            building.id,
            level.id,
            elevation.id,
            updates={"reference_type": "ABSOLUTE"},
        )


def test_update_rejects_unknown_fields(
    db_session,
    project_building_level,
):
    project, building, level = project_building_level

    elevation = create_elevation(
        db_session,
        project,
        building,
        level,
    )

    with pytest.raises(service.InvalidPhysicalStructureDataError):
        service.update_level_elevation(
            db_session,
            project.id,
            building.id,
            level.id,
            elevation.id,
            updates={"unsupported_field": "value"},
        )


def test_get_nonexistent_elevation_raises_not_found(
    db_session,
    project_building_level,
):
    project, building, level = project_building_level

    with pytest.raises(service.LevelElevationNotFoundError):
        service.get_level_elevation(
            db_session,
            project.id,
            building.id,
            level.id,
            uuid4(),
        )

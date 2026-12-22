from decimal import Decimal
from uuid import uuid4

import pytest

from app.modules.physical_structure import service
from app.modules.physical_structure.models import Building, Level
from app.modules.projects.models import Project, ProjectType


@pytest.fixture
def project_building_level(db_session):
    project_type = ProjectType(
        code=f"LHT-{uuid4().hex[:8]}",
        name="Level Height Test Type",
    )
    db_session.add(project_type)
    db_session.flush()

    project = Project(
        project_code=f"LHT-{uuid4().hex[:8]}",
        name="Level Height Test Project",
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


def create_height(
    db_session,
    project,
    building,
    level,
    **overrides,
):
    payload = {
        "height_type": "GROSS_HEIGHT",
        "value": Decimal("3.5000"),
        "unit": "m",
    }
    payload.update(overrides)

    return service.create_level_height(
        db_session,
        project.id,
        building.id,
        level.id,
        **payload,
    )


def test_create_level_height(db_session, project_building_level):
    project, building, level = project_building_level

    height = create_height(db_session, project, building, level)

    assert height.id is not None
    assert height.level_id == level.id
    assert height.height_type == "GROSS_HEIGHT"
    assert height.value == Decimal("3.5000")
    assert height.unit == "m"


def test_multiple_heights_of_same_type_are_allowed(
    db_session,
    project_building_level,
):
    project, building, level = project_building_level

    first = create_height(
        db_session,
        project,
        building,
        level,
        value=Decimal("3.5000"),
    )
    second = create_height(
        db_session,
        project,
        building,
        level,
        value=Decimal("3.6500"),
    )

    assert first.id != second.id
    assert first.height_type == second.height_type

    results = service.list_level_heights(
        db_session,
        project.id,
        building.id,
        level.id,
    )
    assert len(results) == 2


def test_list_heights_returns_only_requested_level(
    db_session,
    project_building_level,
):
    project, building, level = project_building_level

    create_height(db_session, project, building, level)

    other_level = Level(
        building_id=building.id,
        name="First Floor",
        level_type="FLOOR",
        composition_type="ELEMENT",
        lifecycle_status="ACTIVE",
    )
    db_session.add(other_level)
    db_session.flush()

    create_height(
        db_session,
        project,
        building,
        other_level,
        value=Decimal("3.2000"),
    )

    results = service.list_level_heights(
        db_session,
        project.id,
        building.id,
        level.id,
    )

    assert len(results) == 1
    assert results[0].level_id == level.id


def test_update_level_height(db_session, project_building_level):
    project, building, level = project_building_level

    height = create_height(db_session, project, building, level)

    updated = service.update_level_height(
        db_session,
        project.id,
        building.id,
        level.id,
        height.id,
        updates={
            "height_type": "NET_HEIGHT",
            "value": Decimal("3.1000"),
            "unit": "m",
        },
    )

    assert updated.height_type == "NET_HEIGHT"
    assert updated.value == Decimal("3.1000")


@pytest.mark.parametrize(
    "payload",
    [
        {"height_type": "INVALID"},
        {"value": Decimal(0)},
        {"value": Decimal(-1)},
        {"unit": "   "},
    ],
)
def test_create_rejects_invalid_height_data(
    db_session,
    project_building_level,
    payload,
):
    project, building, level = project_building_level

    with pytest.raises(service.InvalidPhysicalStructureDataError):
        create_height(
            db_session,
            project,
            building,
            level,
            **payload,
        )


def test_update_rejects_unknown_fields(
    db_session,
    project_building_level,
):
    project, building, level = project_building_level
    height = create_height(db_session, project, building, level)

    with pytest.raises(service.InvalidPhysicalStructureDataError):
        service.update_level_height(
            db_session,
            project.id,
            building.id,
            level.id,
            height.id,
            updates={"unsupported_field": "value"},
        )


def test_get_nonexistent_height_raises_not_found(
    db_session,
    project_building_level,
):
    project, building, level = project_building_level

    with pytest.raises(service.LevelHeightNotFoundError):
        service.get_level_height(
            db_session,
            project.id,
            building.id,
            level.id,
            uuid4(),
        )


def test_archived_project_rejects_height_creation(
    db_session,
    project_building_level,
):
    project, building, level = project_building_level
    project.record_status = "ARCHIVED"
    db_session.flush()

    with pytest.raises(service.ArchivedProjectError):
        create_height(db_session, project, building, level)

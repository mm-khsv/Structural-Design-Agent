from uuid import uuid4

import pytest

from app.modules.physical_structure import service
from app.modules.physical_structure.models import Building, Level
from app.modules.projects.models import Project, ProjectType


@pytest.fixture
def project_and_building(db_session):
    project_type = ProjectType(
        code=f"TEST-{uuid4().hex[:8]}",
        name="Test Project Type",
    )
    db_session.add(project_type)
    db_session.flush()

    project = Project(
        project_code=f"PRJ-{uuid4().hex[:8]}",
        name="Test Project",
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

    return project, building


def add_level(
    db_session,
    building_id,
    *,
    name="Test Level",
    parent_level_id=None,
    lifecycle_status="ACTIVE",
    sort_order=0,
):
    level = Level(
        building_id=building_id,
        name=name,
        parent_level_id=parent_level_id,
        lifecycle_status=lifecycle_status,
        sort_order=sort_order,
    )
    db_session.add(level)
    db_session.flush()
    return level


def test_create_root_level(db_session, project_and_building):
    project, building = project_and_building

    level = service.create_level(
        db_session,
        project.id,
        building.id,
        name="Ground Floor",
        level_type="GROUND",
    )

    assert level.name == "Ground Floor"
    assert level.level_type == "GROUND"
    assert level.parent_level_id is None
    assert level.lifecycle_status == "ACTIVE"


def test_create_child_level_under_active_parent(
    db_session,
    project_and_building,
):
    project, building = project_and_building

    parent = service.create_level(
        db_session,
        project.id,
        building.id,
        name="Ground Floor",
    )

    child = service.create_level(
        db_session,
        project.id,
        building.id,
        name="Mezzanine",
        parent_level_id=parent.id,
        composition_type="PARTIAL",
    )

    assert child.parent_level_id == parent.id
    assert child.composition_type == "PARTIAL"


def test_create_level_under_inactive_parent_is_rejected(
    db_session,
    project_and_building,
):
    project, building = project_and_building

    parent = add_level(
        db_session,
        building.id,
        lifecycle_status="INACTIVE",
    )

    with pytest.raises(
        service.InvalidPhysicalStructureDataError
    ):
        service.create_level(
            db_session,
            project.id,
            building.id,
            name="Child Level",
            parent_level_id=parent.id,
        )


def test_create_level_rejects_inactive_ancestor(
    db_session,
    project_and_building,
):
    project, building = project_and_building

    inactive_root = add_level(
        db_session,
        building.id,
        name="Inactive Root",
        lifecycle_status="INACTIVE",
    )

    active_child = add_level(
        db_session,
        building.id,
        name="Active Child",
        parent_level_id=inactive_root.id,
        lifecycle_status="ACTIVE",
    )

    with pytest.raises(
        service.InvalidPhysicalStructureDataError,
        match="ancestor",
    ):
        service.create_level(
            db_session,
            project.id,
            building.id,
            name="New Child",
            parent_level_id=active_child.id,
        )


def test_update_level_prevents_hierarchy_cycle(
    db_session,
    project_and_building,
):
    project, building = project_and_building

    root = service.create_level(
        db_session,
        project.id,
        building.id,
        name="Root",
    )

    child = service.create_level(
        db_session,
        project.id,
        building.id,
        name="Child",
        parent_level_id=root.id,
    )

    with pytest.raises(service.HierarchyCycleError):
        service.update_level(
            db_session,
            project.id,
            building.id,
            root.id,
            updates={"parent_level_id": child.id},
        )


def test_update_level_rejects_parent_with_inactive_ancestor(
    db_session,
    project_and_building,
):
    project, building = project_and_building

    inactive_root = add_level(
        db_session,
        building.id,
        name="Inactive Root",
        lifecycle_status="INACTIVE",
    )

    active_parent = add_level(
        db_session,
        building.id,
        name="Active Parent",
        parent_level_id=inactive_root.id,
    )

    target = add_level(
        db_session,
        building.id,
        name="Target",
    )

    with pytest.raises(
        service.InvalidPhysicalStructureDataError,
        match="ancestor",
    ):
        service.update_level(
            db_session,
            project.id,
            building.id,
            target.id,
            updates={"parent_level_id": active_parent.id},
        )


def test_activate_level_with_inactive_ancestor_is_rejected(
    db_session,
    project_and_building,
):
    project, building = project_and_building

    inactive_root = add_level(
        db_session,
        building.id,
        name="Inactive Root",
        lifecycle_status="INACTIVE",
    )

    inactive_child = add_level(
        db_session,
        building.id,
        name="Inactive Child",
        parent_level_id=inactive_root.id,
        lifecycle_status="INACTIVE",
    )

    with pytest.raises(
        service.InvalidPhysicalStructureDataError,
        match="ancestor",
    ):
        service.set_level_lifecycle_status(
            db_session,
            project.id,
            building.id,
            inactive_child.id,
            "ACTIVE",
        )


def test_cannot_deactivate_level_with_active_descendant(
    db_session,
    project_and_building,
):
    project, building = project_and_building

    root = add_level(
        db_session,
        building.id,
        name="Root",
    )

    child = add_level(
        db_session,
        building.id,
        name="Child",
        parent_level_id=root.id,
    )

    add_level(
        db_session,
        building.id,
        name="Grandchild",
        parent_level_id=child.id,
    )

    with pytest.raises(
        service.InvalidPhysicalStructureDataError,
        match="active descendants",
    ):
        service.set_level_lifecycle_status(
            db_session,
            project.id,
            building.id,
            root.id,
            "INACTIVE",
        )


def test_deactivation_does_not_change_descendant_statuses(
    db_session,
    project_and_building,
):
    project, building = project_and_building

    root = add_level(
        db_session,
        building.id,
        name="Root",
    )

    child = add_level(
        db_session,
        building.id,
        name="Child",
        parent_level_id=root.id,
        lifecycle_status="INACTIVE",
    )

    grandchild = add_level(
        db_session,
        building.id,
        name="Grandchild",
        parent_level_id=child.id,
        lifecycle_status="RETIRED",
    )

    service.set_level_lifecycle_status(
        db_session,
        project.id,
        building.id,
        root.id,
        "INACTIVE",
    )

    db_session.refresh(child)
    db_session.refresh(grandchild)

    assert child.lifecycle_status == "INACTIVE"
    assert grandchild.lifecycle_status == "RETIRED"


def test_update_level_fields(db_session, project_and_building):
    project, building = project_and_building

    level = service.create_level(
        db_session,
        project.id,
        building.id,
        name="Old Name",
    )

    updated = service.update_level(
        db_session,
        project.id,
        building.id,
        level.id,
        updates={
            "name": "New Name",
            "sort_order": 5,
            "level_type": "FLOOR",
        },
    )

    assert updated.name == "New Name"
    assert updated.sort_order == 5
    assert updated.level_type == "FLOOR"


def test_list_levels_can_exclude_inactive(
    db_session,
    project_and_building,
):
    project, building = project_and_building

    active = add_level(
        db_session,
        building.id,
        name="Active Level",
        lifecycle_status="ACTIVE",
    )

    inactive = add_level(
        db_session,
        building.id,
        name="Inactive Level",
        lifecycle_status="INACTIVE",
    )

    all_levels = service.list_levels(
        db_session,
        project.id,
        building.id,
    )

    active_levels = service.list_levels(
        db_session,
        project.id,
        building.id,
        include_inactive=False,
    )

    assert {item.id for item in all_levels} == {
        active.id,
        inactive.id,
    }

    assert {item.id for item in active_levels} == {
        active.id,
    }


def test_level_cannot_be_accessed_through_another_building(
    db_session,
    project_and_building,
):
    project, building = project_and_building

    other_building = Building(
        project_id=project.id,
        name="Other Building",
        node_type="BUILDING",
        lifecycle_status="ACTIVE",
    )
    db_session.add(other_building)
    db_session.flush()

    level = add_level(
        db_session,
        building.id,
        name="Original Level",
    )

    with pytest.raises(service.LevelNotFoundError):
        service.get_level(
            db_session,
            other_building.id,
            level.id,
        )


def test_archived_project_rejects_level_creation(
    db_session,
    project_and_building,
):
    project, building = project_and_building

    project.record_status = "ARCHIVED"
    db_session.flush()

    with pytest.raises(service.ArchivedProjectError):
        service.create_level(
            db_session,
            project.id,
            building.id,
            name="Forbidden Level",
        )


def test_create_level_rejects_invalid_sort_order(
    db_session,
    project_and_building,
):
    project, building = project_and_building

    with pytest.raises(
        service.InvalidPhysicalStructureDataError
    ):
        service.create_level(
            db_session,
            project.id,
            building.id,
            name="Invalid Level",
            sort_order=True,
        )


def test_create_level_rejects_invalid_composition_type(
    db_session,
    project_and_building,
):
    project, building = project_and_building

    with pytest.raises(
        service.InvalidPhysicalStructureDataError
    ):
        service.create_level(
            db_session,
            project.id,
            building.id,
            name="Invalid Level",
            composition_type="INVALID",
        )

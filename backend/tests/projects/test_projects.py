from datetime import date

import pytest

from app.modules.projects.schemas import (
    ProjectCreate,
    ProjectTypeCreate,
    ProjectUpdate,
)
from app.modules.projects.service import (
    ArchivedProjectError,
    ProjectTypeInactiveError,
    create_project,
    create_project_type,
    update_project,
)


def create_active_project_type(db_session):
    return create_project_type(
        db_session,
        ProjectTypeCreate(
            code="RESIDENTIAL",
            name="Residential",
        ),
    )


def test_create_project_generates_code(db_session):
    project_type = create_active_project_type(db_session)

    project = create_project(
        db_session,
        ProjectCreate(
            name="Residential Tower",
            project_type_id=project_type.id,
        ),
    )

    expected_prefix = f"FRZ-{date.today().year}-"

    assert project.id is not None
    assert project.project_code.startswith(expected_prefix)
    assert project.project_code == f"{expected_prefix}0001"
    assert project.project_status == "PLANNED"
    assert project.record_status == "DRAFT"


def test_create_project_rejects_inactive_type(db_session):
    project_type = create_active_project_type(db_session)
    project_type.is_active = False
    db_session.flush()

    with pytest.raises(ProjectTypeInactiveError):
        create_project(
            db_session,
            ProjectCreate(
                name="Rejected Project",
                project_type_id=project_type.id,
            ),
        )


def test_update_project(db_session):
    project_type = create_active_project_type(db_session)

    project = create_project(
        db_session,
        ProjectCreate(
            name="Original Name",
            project_type_id=project_type.id,
        ),
    )

    updated = update_project(
        db_session,
        project.id,
        ProjectUpdate(name="Updated Name"),
    )

    assert updated.name == "Updated Name"
    assert updated.project_code == project.project_code


def test_archived_project_cannot_be_updated(db_session):
    project_type = create_active_project_type(db_session)

    project = create_project(
        db_session,
        ProjectCreate(
            name="Archived Project",
            project_type_id=project_type.id,
        ),
    )

    project.record_status = "ARCHIVED"
    db_session.flush()

    with pytest.raises(ArchivedProjectError):
        update_project(
            db_session,
            project.id,
            ProjectUpdate(name="Should Not Change"),
        )

    assert project.name == "Archived Project"

import pytest

from app.modules.projects.schemas import (
    ProjectTypeCreate,
    ProjectTypeUpdate,
)
from app.modules.projects.service import (
    DuplicateProjectTypeCodeError,
    create_project_type,
    get_project_type,
    list_project_types,
    update_project_type,
)


def test_create_project_type(db_session):
    data = ProjectTypeCreate(
        code="RESIDENTIAL",
        name="Residential",
        description="Residential projects",
    )

    result = create_project_type(db_session, data)

    assert result.id is not None
    assert result.code == "RESIDENTIAL"
    assert result.name == "Residential"
    assert result.is_active is True


def test_list_project_types_active_only(db_session):
    active_type = create_project_type(
        db_session,
        ProjectTypeCreate(code="ACTIVE", name="Active"),
    )
    inactive_type = create_project_type(
        db_session,
        ProjectTypeCreate(code="INACTIVE", name="Inactive"),
    )

    update_project_type(
        db_session,
        inactive_type.id,
        ProjectTypeUpdate(is_active=False),
    )

    active_types = list_project_types(db_session, active_only=True)

    assert active_type in active_types
    assert inactive_type not in active_types


def test_get_project_type(db_session):
    created = create_project_type(
        db_session,
        ProjectTypeCreate(code="OFFICE", name="Office"),
    )

    result = get_project_type(db_session, created.id)

    assert result.id == created.id
    assert result.code == "OFFICE"


def test_update_project_type(db_session):
    created = create_project_type(
        db_session,
        ProjectTypeCreate(code="INDUSTRIAL", name="Industrial"),
    )

    result = update_project_type(
        db_session,
        created.id,
        ProjectTypeUpdate(
            name="Industrial Complex",
            is_active=False,
        ),
    )

    assert result.name == "Industrial Complex"
    assert result.is_active is False


def test_duplicate_project_type_code(db_session):
    data = ProjectTypeCreate(code="DUPLICATE", name="First")

    create_project_type(db_session, data)

    with pytest.raises(DuplicateProjectTypeCodeError):
        create_project_type(
            db_session,
            ProjectTypeCreate(code="DUPLICATE", name="Second"),
        )

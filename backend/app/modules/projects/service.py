from datetime import date
from typing import Any
from uuid import UUID

from sqlalchemy import Integer, cast, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.modules.projects.models import Project, ProjectType
from app.modules.projects.schemas import (
    ProjectCreate,
    ProjectTypeCreate,
    ProjectTypeUpdate,
    ProjectUpdate,
)


class ProjectNotFoundError(Exception):
    pass


class ProjectTypeNotFoundError(Exception):
    pass


class ProjectTypeInactiveError(Exception):
    pass


class ArchivedProjectError(Exception):
    pass


class DuplicateProjectTypeCodeError(Exception):
    pass


class InvalidProjectDataError(Exception):
    pass


# -------------------------
# Project Type Services
# -------------------------

def create_project_type(
    db: Session,
    data: ProjectTypeCreate,
) -> ProjectType:
    project_type = ProjectType(**data.model_dump())

    db.add(project_type)

    try:
        db.commit()
        db.refresh(project_type)
    except IntegrityError as exc:
        db.rollback()
        raise DuplicateProjectTypeCodeError from exc

    return project_type


def list_project_types(
    db: Session,
    active_only: bool = False,
) -> list[ProjectType]:
    statement = select(ProjectType).order_by(ProjectType.name)

    if active_only:
        statement = statement.where(ProjectType.is_active.is_(True))

    return list(db.scalars(statement).all())


def get_project_type(
    db: Session,
    project_type_id: UUID,
) -> ProjectType:
    project_type = db.get(ProjectType, project_type_id)

    if project_type is None:
        raise ProjectTypeNotFoundError

    return project_type


def update_project_type(
    db: Session,
    project_type_id: UUID,
    data: ProjectTypeUpdate,
) -> ProjectType:
    project_type = get_project_type(db, project_type_id)
    changes = data.model_dump(exclude_unset=True)

    if "name" in changes and changes["name"] is None:
        raise InvalidProjectDataError("Project type name cannot be null.")

    if "is_active" in changes and changes["is_active"] is None:
        raise InvalidProjectDataError("is_active cannot be null.")

    for field, value in changes.items():
        setattr(project_type, field, value)

    try:
        db.commit()
        db.refresh(project_type)
    except IntegrityError as exc:
        db.rollback()
        raise InvalidProjectDataError("Project type update failed.") from exc

    return project_type


# -------------------------
# Project Services
# -------------------------

def _generate_project_code(db: Session) -> str:
    year = date.today().year
    prefix = f"FRZ-{year}-"

    lock_key = f"project-code:{year}"

    # Serialize project-code generation for the current year.
    db.execute(
        select(
            func.pg_advisory_xact_lock(
                func.hashtextextended(lock_key, 0)
            )
        )
    )

    current_max = db.scalar(
        select(
            func.coalesce(
                func.max(
                    cast(
                        func.substr(Project.project_code, len(prefix) + 1),
                        Integer,
                    )
                ),
                0,
            )
        ).where(Project.project_code.like(f"{prefix}%"))
    )

    next_number = current_max + 1

    return f"{prefix}{next_number:04d}"


def create_project(
    db: Session,
    data: ProjectCreate,
) -> Project:
    project_type = db.get(ProjectType, data.project_type_id)

    if project_type is None:
        raise ProjectTypeNotFoundError

    if not project_type.is_active:
        raise ProjectTypeInactiveError

    project_code = _generate_project_code(db)

    project = Project(
        project_code=project_code,
        project_status="PLANNED",
        record_status="DRAFT",
        **data.model_dump(),
    )

    db.add(project)

    try:
        db.commit()
        db.refresh(project)
    except IntegrityError:
        db.rollback()
        raise

    return project


def get_project(
    db: Session,
    project_id: UUID,
) -> Project:
    project = db.get(Project, project_id)

    if project is None:
        raise ProjectNotFoundError

    return project


def list_projects(
    db: Session,
    skip: int = 0,
    limit: int = 50,
) -> list[Project]:
    statement = (
        select(Project)
        .order_by(Project.created_at.desc())
        .offset(skip)
        .limit(limit)
    )

    return list(db.scalars(statement).all())


def update_project(
    db: Session,
    project_id: UUID,
    data: ProjectUpdate,
) -> Project:
    project = get_project(db, project_id)

    if project.record_status == "ARCHIVED":
        raise ArchivedProjectError

    changes: dict[str, Any] = data.model_dump(exclude_unset=True)

    if "name" in changes and changes["name"] is None:
        raise InvalidProjectDataError("Project name cannot be null.")

    if "project_type_id" in changes:
        if changes["project_type_id"] is None:
            raise InvalidProjectDataError("Project type cannot be null.")

        project_type = db.get(ProjectType, changes["project_type_id"])

        if project_type is None:
            raise ProjectTypeNotFoundError

        if not project_type.is_active:
            raise ProjectTypeInactiveError

    new_start_date = changes.get("start_date", project.start_date)
    new_end_date = changes.get(
        "expected_end_date",
        project.expected_end_date,
    )

    if (
        new_start_date is not None
        and new_end_date is not None
        and new_end_date < new_start_date
    ):
        raise InvalidProjectDataError(
            "Expected end date cannot be earlier than start date."
        )

    for field, value in changes.items():
        setattr(project, field, value)

    try:
        db.commit()
        db.refresh(project)
    except IntegrityError as exc:
        db.rollback()
        raise InvalidProjectDataError("Project update failed.") from exc

    return project

from datetime import date
from typing import Any
from uuid import UUID

from sqlalchemy import Integer, cast, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.modules.projects.models import (
    Project,
    ProjectContact,
    ProjectIdentifier,
    ProjectParty,
    ProjectPartyRole,
    ProjectType,
)
from app.modules.projects.schemas import (
    ProjectContactCreate,
    ProjectContactUpdate,
    ProjectCreate,
    ProjectIdentifierCreate,
    ProjectPartyCreate,
    ProjectPartyRoleCreate,
    ProjectPartyUpdate,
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

    if not changes:
        raise InvalidProjectDataError(
            "At least one project type field must be provided."
        )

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

    if not changes:
        raise InvalidProjectDataError(
            "At least one project field must be provided."
        )

    if "name" in changes and changes["name"] is None:
        raise InvalidProjectDataError("Project name cannot be null.")

    if "project_status" in changes and changes["project_status"] is None:
        raise InvalidProjectDataError("Project status cannot be null.")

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

# PDM02_EXTENSIONS
# -------------------------
# PDM-02: Parties, Roles, Contacts and Identifiers
# -------------------------

class ProjectPartyNotFoundError(Exception):
    pass


class ProjectPartyRoleNotFoundError(Exception):
    pass


class ProjectContactNotFoundError(Exception):
    pass


class ProjectIdentifierNotFoundError(Exception):
    pass


class ProjectDataConflictError(Exception):
    pass


def _ensure_project_editable(db: Session, project_id: UUID) -> Project:
    project = get_project(db, project_id)
    if project.record_status == "ARCHIVED":
        raise ArchivedProjectError
    return project


def _commit_or_conflict(db: Session, message: str = "Data conflict.") -> None:
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise ProjectDataConflictError(message) from exc
    except Exception:
        db.rollback()
        raise


# Parties

def create_project_party(
    db: Session, project_id: UUID, data: ProjectPartyCreate
) -> ProjectParty:
    _ensure_project_editable(db, project_id)
    party = ProjectParty(project_id=project_id, **data.model_dump())
    db.add(party)
    _commit_or_conflict(db, "Could not create project party.")
    db.refresh(party)
    return party


def list_project_parties(db: Session, project_id: UUID) -> list[ProjectParty]:
    get_project(db, project_id)
    return list(db.scalars(
        select(ProjectParty)
        .where(ProjectParty.project_id == project_id)
        .order_by(ProjectParty.name)
    ).all())


def get_project_party(
    db: Session, project_id: UUID, party_id: UUID
) -> ProjectParty:
    party = db.get(ProjectParty, party_id)
    if party is None or party.project_id != project_id:
        raise ProjectPartyNotFoundError
    return party


def update_project_party(
    db: Session, project_id: UUID, party_id: UUID, data: ProjectPartyUpdate
) -> ProjectParty:
    _ensure_project_editable(db, project_id)
    party = get_project_party(db, project_id, party_id)

    changes = data.model_dump(exclude_unset=True)

    if not changes:
        raise InvalidProjectDataError(
            "At least one project party field must be provided."
        )

    for field, value in changes.items():
        if value is not None:
            setattr(party, field, value)
    _commit_or_conflict(db, "Could not update project party.")
    db.refresh(party)
    return party


# Roles

def list_project_party_roles(
    db: Session, project_id: UUID, party_id: UUID
) -> list[ProjectPartyRole]:
    get_project_party(db, project_id, party_id)
    return list(db.scalars(
        select(ProjectPartyRole)
        .where(
            ProjectPartyRole.project_id == project_id,
            ProjectPartyRole.project_party_id == party_id,
        )
        .order_by(ProjectPartyRole.role_code)
    ).all())


def create_project_party_role(
    db: Session, project_id: UUID, party_id: UUID, data: ProjectPartyRoleCreate
) -> ProjectPartyRole:
    _ensure_project_editable(db, project_id)
    get_project_party(db, project_id, party_id)

    values = data.model_dump()
    if values["is_primary"]:
        current = db.scalars(
            select(ProjectPartyRole).where(
                ProjectPartyRole.project_id == project_id,
                ProjectPartyRole.role_code == values["role_code"],
                ProjectPartyRole.is_primary.is_(True),
            )
        ).all()
        for role in current:
            role.is_primary = False

    role = ProjectPartyRole(
        project_id=project_id,
        project_party_id=party_id,
        **values,
    )
    db.add(role)
    _commit_or_conflict(db, "Role already exists or primary role conflicts.")
    db.refresh(role)
    return role


def delete_project_party_role(
    db: Session, project_id: UUID, party_id: UUID, role_id: UUID
) -> None:
    _ensure_project_editable(db, project_id)
    get_project_party(db, project_id, party_id)
    role = db.get(ProjectPartyRole, role_id)
    if (
        role is None
        or role.project_id != project_id
        or role.project_party_id != party_id
    ):
        raise ProjectPartyRoleNotFoundError
    db.delete(role)
    _commit_or_conflict(db, "Could not delete project party role.")


# Contacts

def list_project_contacts(
    db: Session, project_id: UUID, party_id: UUID
) -> list[ProjectContact]:
    get_project_party(db, project_id, party_id)
    return list(db.scalars(
        select(ProjectContact)
        .where(ProjectContact.project_party_id == party_id)
        .order_by(ProjectContact.is_primary.desc(), ProjectContact.full_name)
    ).all())


def create_project_contact(
    db: Session, project_id: UUID, party_id: UUID, data: ProjectContactCreate
) -> ProjectContact:
    _ensure_project_editable(db, project_id)
    get_project_party(db, project_id, party_id)
    values = data.model_dump()

    if values["is_primary"]:
        current = db.scalars(
            select(ProjectContact).where(
                ProjectContact.project_party_id == party_id,
                ProjectContact.is_primary.is_(True),
            )
        ).all()
        for contact in current:
            contact.is_primary = False

    contact = ProjectContact(project_party_id=party_id, **values)
    db.add(contact)
    _commit_or_conflict(db, "Primary contact conflict.")
    db.refresh(contact)
    return contact


def update_project_contact(
    db: Session, project_id: UUID, party_id: UUID,
    contact_id: UUID, data: ProjectContactUpdate
) -> ProjectContact:
    _ensure_project_editable(db, project_id)
    get_project_party(db, project_id, party_id)
    contact = db.get(ProjectContact, contact_id)
    if contact is None or contact.project_party_id != party_id:
        raise ProjectContactNotFoundError

    changes = data.model_dump(exclude_unset=True)

    if not changes:
        raise InvalidProjectDataError(
            "At least one project contact field must be provided."
        )

    if changes.get("is_primary") is True:
        current = db.scalars(
            select(ProjectContact).where(
                ProjectContact.project_party_id == party_id,
                ProjectContact.is_primary.is_(True),
                ProjectContact.id != contact_id,
            )
        ).all()
        for item in current:
            item.is_primary = False

    for field, value in changes.items():
        setattr(contact, field, value)

    _commit_or_conflict(db, "Could not update contact.")
    db.refresh(contact)
    return contact


def delete_project_contact(
    db: Session, project_id: UUID, party_id: UUID, contact_id: UUID
) -> None:
    _ensure_project_editable(db, project_id)
    get_project_party(db, project_id, party_id)
    contact = db.get(ProjectContact, contact_id)
    if contact is None or contact.project_party_id != party_id:
        raise ProjectContactNotFoundError
    db.delete(contact)
    _commit_or_conflict(db, "Could not delete contact.")


# External identifiers

def list_project_identifiers(
    db: Session, project_id: UUID
) -> list[ProjectIdentifier]:
    get_project(db, project_id)
    return list(db.scalars(
        select(ProjectIdentifier)
        .where(ProjectIdentifier.project_id == project_id)
        .order_by(ProjectIdentifier.identifier_type)
    ).all())


def create_project_identifier(
    db: Session, project_id: UUID, data: ProjectIdentifierCreate
) -> ProjectIdentifier:
    _ensure_project_editable(db, project_id)
    identifier = ProjectIdentifier(
        project_id=project_id, **data.model_dump()
    )
    db.add(identifier)
    _commit_or_conflict(db, "External identifier already exists.")
    db.refresh(identifier)
    return identifier


def delete_project_identifier(
    db: Session, project_id: UUID, identifier_id: UUID
) -> None:
    _ensure_project_editable(db, project_id)
    identifier = db.get(ProjectIdentifier, identifier_id)
    if identifier is None or identifier.project_id != project_id:
        raise ProjectIdentifierNotFoundError
    db.delete(identifier)
    _commit_or_conflict(db, "Could not delete external identifier.")

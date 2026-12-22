from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.modules.projects import service
from app.modules.projects.schemas import (
    ProjectContactCreate,
    ProjectContactRead,
    ProjectContactUpdate,
    ProjectCreate,
    ProjectIdentifierCreate,
    ProjectIdentifierRead,
    ProjectPartyCreate,
    ProjectPartyRead,
    ProjectPartyRoleCreate,
    ProjectPartyRoleRead,
    ProjectPartyUpdate,
    ProjectRead,
    ProjectTypeCreate,
    ProjectTypeRead,
    ProjectTypeUpdate,
    ProjectUpdate,
)

# ruff: noqa: B008

router = APIRouter(tags=["Projects"])


# -------------------------
# Project Type Endpoints
# -------------------------

@router.post(
    "/project-types",
    response_model=ProjectTypeRead,
    status_code=status.HTTP_201_CREATED,
)
def create_project_type(
    data: ProjectTypeCreate,
    db: Session = Depends(get_db),
):
    try:
        return service.create_project_type(db, data)
    except service.DuplicateProjectTypeCodeError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Project type code already exists.",
        ) from exc


@router.get(
    "/project-types",
    response_model=list[ProjectTypeRead],
)
def list_project_types(
    active_only: bool = False,
    db: Session = Depends(get_db),
):
    return service.list_project_types(db, active_only=active_only)


@router.get(
    "/project-types/{project_type_id}",
    response_model=ProjectTypeRead,
)
def get_project_type(
    project_type_id: UUID,
    db: Session = Depends(get_db),
):
    try:
        return service.get_project_type(db, project_type_id)
    except service.ProjectTypeNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project type not found.",
        ) from exc


@router.patch(
    "/project-types/{project_type_id}",
    response_model=ProjectTypeRead,
)
def update_project_type(
    project_type_id: UUID,
    data: ProjectTypeUpdate,
    db: Session = Depends(get_db),
):
    try:
        return service.update_project_type(db, project_type_id, data)
    except service.ProjectTypeNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project type not found.",
        ) from exc
    except service.InvalidProjectDataError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc


# -------------------------
# Project Endpoints
# -------------------------

@router.post(
    "/projects",
    response_model=ProjectRead,
    status_code=status.HTTP_201_CREATED,
)
def create_project(
    data: ProjectCreate,
    db: Session = Depends(get_db),
):
    try:
        return service.create_project(db, data)
    except service.ProjectTypeNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project type not found.",
        ) from exc
    except service.ProjectTypeInactiveError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Inactive project types cannot be used.",
        ) from exc
    except IntegrityError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Project could not be created due to a data conflict.",
        ) from exc


@router.get(
    "/projects",
    response_model=list[ProjectRead],
)
def list_projects(
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=100),
    db: Session = Depends(get_db),
):
    return service.list_projects(db, skip=skip, limit=limit)


@router.get(
    "/projects/{project_id}",
    response_model=ProjectRead,
)
def get_project(
    project_id: UUID,
    db: Session = Depends(get_db),
):
    try:
        return service.get_project(db, project_id)
    except service.ProjectNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project not found.",
        ) from exc


@router.patch(
    "/projects/{project_id}",
    response_model=ProjectRead,
)
def update_project(
    project_id: UUID,
    data: ProjectUpdate,
    db: Session = Depends(get_db),
):
    try:
        return service.update_project(db, project_id, data)
    except service.ProjectNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project not found.",
        ) from exc
    except service.ProjectTypeNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project type not found.",
        ) from exc
    except service.ProjectTypeInactiveError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Inactive project types cannot be assigned.",
        ) from exc
    except service.ArchivedProjectError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Archived projects cannot be modified.",
        ) from exc
    except service.InvalidProjectDataError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc


# PDM02_EXTENSIONS
# -------------------------
# PDM-02: Project Parties
# -------------------------

def _raise_project_error(exc):
    if isinstance(exc, service.ProjectNotFoundError):
        code, message = 404, "Project not found."
    elif isinstance(exc, service.ProjectPartyNotFoundError):
        code, message = 404, "Project party not found."
    elif isinstance(exc, service.ProjectPartyRoleNotFoundError):
        code, message = 404, "Project party role not found."
    elif isinstance(exc, service.ProjectContactNotFoundError):
        code, message = 404, "Project contact not found."
    elif isinstance(exc, service.ProjectIdentifierNotFoundError):
        code, message = 404, "Project identifier not found."
    elif isinstance(exc, service.ArchivedProjectError):
        code, message = 409, "Archived projects cannot be modified."
    elif isinstance(exc, service.ProjectDataConflictError):
        code, message = 409, str(exc)
    elif isinstance(exc, service.InvalidProjectDataError):
        code, message = 422, str(exc)
    else:
        raise exc
    raise HTTPException(status_code=code, detail=message) from exc


@router.post(
    "/projects/{project_id}/parties",
    response_model=ProjectPartyRead,
    status_code=status.HTTP_201_CREATED,
)
def create_project_party(
    project_id: UUID, data: ProjectPartyCreate,
    db: Session = Depends(get_db),
):
    try:
        return service.create_project_party(db, project_id, data)
    except (
        service.ProjectNotFoundError, service.ArchivedProjectError,
        service.ProjectDataConflictError,
    ) as exc:
        _raise_project_error(exc)


@router.get(
    "/projects/{project_id}/parties",
    response_model=list[ProjectPartyRead],
)
def list_project_parties(
    project_id: UUID, db: Session = Depends(get_db),
):
    try:
        return service.list_project_parties(db, project_id)
    except (service.ProjectNotFoundError, service.ArchivedProjectError) as exc:
        _raise_project_error(exc)


@router.patch(
    "/projects/{project_id}/parties/{party_id}",
    response_model=ProjectPartyRead,
)
def update_project_party(
    project_id: UUID, party_id: UUID, data: ProjectPartyUpdate,
    db: Session = Depends(get_db),
):
    try:
        return service.update_project_party(db, project_id, party_id, data)
    except (
        service.ProjectNotFoundError, service.ProjectPartyNotFoundError,
        service.ArchivedProjectError, service.ProjectDataConflictError,
        service.InvalidProjectDataError,
    ) as exc:
        _raise_project_error(exc)


@router.post(
    "/projects/{project_id}/parties/{party_id}/roles",
    response_model=ProjectPartyRoleRead,
    status_code=status.HTTP_201_CREATED,
)
def create_project_party_role(
    project_id: UUID, party_id: UUID, data: ProjectPartyRoleCreate,
    db: Session = Depends(get_db),
):
    try:
        return service.create_project_party_role(
            db, project_id, party_id, data
        )
    except (
        service.ProjectNotFoundError, service.ProjectPartyNotFoundError,
        service.ArchivedProjectError, service.ProjectDataConflictError,
    ) as exc:
        _raise_project_error(exc)


@router.get(
    "/projects/{project_id}/parties/{party_id}/roles",
    response_model=list[ProjectPartyRoleRead],
)
def list_project_party_roles(
    project_id: UUID, party_id: UUID, db: Session = Depends(get_db),
):
    try:
        return service.list_project_party_roles(db, project_id, party_id)
    except service.ProjectPartyNotFoundError as exc:
        _raise_project_error(exc)


@router.delete(
    "/projects/{project_id}/parties/{party_id}/roles/{role_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_project_party_role(
    project_id: UUID, party_id: UUID, role_id: UUID,
    db: Session = Depends(get_db),
):
    try:
        service.delete_project_party_role(db, project_id, party_id, role_id)
    except (
        service.ProjectNotFoundError, service.ProjectPartyNotFoundError,
        service.ProjectPartyRoleNotFoundError, service.ArchivedProjectError,
        service.ProjectDataConflictError,
    ) as exc:
        _raise_project_error(exc)


# Contacts

@router.post(
    "/projects/{project_id}/parties/{party_id}/contacts",
    response_model=ProjectContactRead,
    status_code=status.HTTP_201_CREATED,
)
def create_project_contact(
    project_id: UUID, party_id: UUID, data: ProjectContactCreate,
    db: Session = Depends(get_db),
):
    try:
        return service.create_project_contact(db, project_id, party_id, data)
    except (
        service.ProjectNotFoundError, service.ProjectPartyNotFoundError,
        service.ArchivedProjectError, service.ProjectDataConflictError,
    ) as exc:
        _raise_project_error(exc)


@router.get(
    "/projects/{project_id}/parties/{party_id}/contacts",
    response_model=list[ProjectContactRead],
)
def list_project_contacts(
    project_id: UUID, party_id: UUID, db: Session = Depends(get_db),
):
    try:
        return service.list_project_contacts(db, project_id, party_id)
    except service.ProjectPartyNotFoundError as exc:
        _raise_project_error(exc)


@router.patch(
    "/projects/{project_id}/parties/{party_id}/contacts/{contact_id}",
    response_model=ProjectContactRead,
)
def update_project_contact(
    project_id: UUID, party_id: UUID, contact_id: UUID,
    data: ProjectContactUpdate, db: Session = Depends(get_db),
):
    try:
        return service.update_project_contact(
            db, project_id, party_id, contact_id, data
        )
    except (
        service.ProjectNotFoundError, service.ProjectPartyNotFoundError,
        service.ProjectContactNotFoundError, service.ArchivedProjectError,
        service.ProjectDataConflictError, service.InvalidProjectDataError,
    ) as exc:
        _raise_project_error(exc)


@router.delete(
    "/projects/{project_id}/parties/{party_id}/contacts/{contact_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_project_contact(
    project_id: UUID, party_id: UUID, contact_id: UUID,
    db: Session = Depends(get_db),
):
    try:
        service.delete_project_contact(db, project_id, party_id, contact_id)
    except (
        service.ProjectNotFoundError, service.ProjectPartyNotFoundError,
        service.ProjectContactNotFoundError, service.ArchivedProjectError,
        service.ProjectDataConflictError,
    ) as exc:
        _raise_project_error(exc)


# External identifiers

@router.post(
    "/projects/{project_id}/identifiers",
    response_model=ProjectIdentifierRead,
    status_code=status.HTTP_201_CREATED,
)
def create_project_identifier(
    project_id: UUID, data: ProjectIdentifierCreate,
    db: Session = Depends(get_db),
):
    try:
        return service.create_project_identifier(db, project_id, data)
    except (
        service.ProjectNotFoundError, service.ArchivedProjectError,
        service.ProjectDataConflictError,
    ) as exc:
        _raise_project_error(exc)


@router.get(
    "/projects/{project_id}/identifiers",
    response_model=list[ProjectIdentifierRead],
)
def list_project_identifiers(
    project_id: UUID, db: Session = Depends(get_db),
):
    try:
        return service.list_project_identifiers(db, project_id)
    except (
        service.ProjectNotFoundError, service.ArchivedProjectError,
    ) as exc:
        _raise_project_error(exc)


@router.delete(
    "/projects/{project_id}/identifiers/{identifier_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_project_identifier(
    project_id: UUID, identifier_id: UUID,
    db: Session = Depends(get_db),
):
    try:
        service.delete_project_identifier(db, project_id, identifier_id)
    except (
        service.ProjectNotFoundError, service.ProjectIdentifierNotFoundError,
        service.ArchivedProjectError, service.ProjectDataConflictError,
    ) as exc:
        _raise_project_error(exc)

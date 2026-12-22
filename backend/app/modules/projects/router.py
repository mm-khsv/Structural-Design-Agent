from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.modules.projects import service
from app.modules.projects.schemas import (
    ProjectCreate,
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

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.modules.physical_structure import service
from app.modules.physical_structure.schemas import (
    BuildingCreate,
    BuildingLifecycleStatusUpdate,
    BuildingRead,
    BuildingUpdate,
    LevelCreate,
    LevelElevationCreate,
    LevelElevationRead,
    LevelElevationUpdate,
    LevelHeightCreate,
    LevelHeightRead,
    LevelHeightUpdate,
    LevelLifecycleStatusUpdate,
    LevelRead,
    LevelUpdate,
    SiteCreate,
    SiteLifecycleStatusUpdate,
    SiteRead,
    SiteUpdate,
    VerticalDatumCreate,
    VerticalDatumRead,
    VerticalDatumUpdate,
)

# ruff: noqa: B008

router = APIRouter(tags=["Physical Structure"])


def _raise_physical_structure_error(exc: Exception) -> None:
    if isinstance(exc, service.ProjectNotFoundError):
        code, message = status.HTTP_404_NOT_FOUND, "Project not found."
    elif isinstance(exc, service.SiteNotFoundError):
        code, message = status.HTTP_404_NOT_FOUND, "Site not found."
    elif isinstance(exc, service.BuildingNotFoundError):
        code, message = status.HTTP_404_NOT_FOUND, "Building not found."
    elif isinstance(exc, service.LevelNotFoundError):
        code, message = status.HTTP_404_NOT_FOUND, "Level not found."
    elif isinstance(exc, service.LevelHeightNotFoundError):
        code, message = status.HTTP_404_NOT_FOUND, "Level height not found."
    elif isinstance(exc, service.LevelElevationNotFoundError):
        code, message = status.HTTP_404_NOT_FOUND, "Level elevation not found."
    elif isinstance(exc, service.VerticalDatumNotFoundError):
        code, message = status.HTTP_404_NOT_FOUND, "Vertical datum not found."
    elif isinstance(
        exc,
        (
            service.BuildingDataConflictError,
            service.LevelDataConflictError,
            service.VerticalDatumDataConflictError,
            service.LevelElevationDataConflictError,
            service.LevelHeightDataConflictError,
        ),
    ):
        code, message = status.HTTP_409_CONFLICT, str(exc)
    elif isinstance(
        exc,
        (service.InvalidHierarchyError, service.HierarchyCycleError),
    ):
        code, message = status.HTTP_422_UNPROCESSABLE_ENTITY, str(exc)
    elif isinstance(exc, service.ArchivedProjectError):
        code, message = (
            status.HTTP_409_CONFLICT,
            "Archived projects cannot be modified.",
        )
    elif isinstance(exc, service.SiteDataConflictError):
        code, message = status.HTTP_409_CONFLICT, str(exc)
    elif isinstance(exc, service.InvalidPhysicalStructureDataError):
        code, message = status.HTTP_422_UNPROCESSABLE_ENTITY, str(exc)
    else:
        raise exc

    raise HTTPException(status_code=code, detail=message) from exc


# ============================================================
# Site Endpoints
# ============================================================


@router.post(
    "/projects/{project_id}/sites",
    response_model=SiteRead,
    status_code=status.HTTP_201_CREATED,
)
def create_site(
    project_id: UUID,
    data: SiteCreate,
    db: Session = Depends(get_db),
):
    try:
        return service.create_site(
            db,
            project_id,
            **data.model_dump(),
        )
    except (
        service.ProjectNotFoundError,
        service.ArchivedProjectError,
        service.SiteDataConflictError,
        service.InvalidPhysicalStructureDataError,
    ) as exc:
        _raise_physical_structure_error(exc)


@router.get(
    "/projects/{project_id}/sites",
    response_model=list[SiteRead],
)
def list_sites(
    project_id: UUID,
    include_inactive: bool = Query(default=True),
    db: Session = Depends(get_db),
):
    try:
        return service.list_sites(
            db,
            project_id,
            include_inactive=include_inactive,
        )
    except service.ProjectNotFoundError as exc:
        _raise_physical_structure_error(exc)


@router.get(
    "/projects/{project_id}/sites/{site_id}",
    response_model=SiteRead,
)
def get_site(
    project_id: UUID,
    site_id: UUID,
    db: Session = Depends(get_db),
):
    try:
        return service.get_site(db, project_id, site_id)
    except service.SiteNotFoundError as exc:
        _raise_physical_structure_error(exc)


@router.patch(
    "/projects/{project_id}/sites/{site_id}",
    response_model=SiteRead,
)
def update_site(
    project_id: UUID,
    site_id: UUID,
    data: SiteUpdate,
    db: Session = Depends(get_db),
):
    updates = data.model_dump(exclude_unset=True)

    if not updates:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="At least one field must be provided.",
        )

    try:
        return service.update_site(
            db,
            project_id,
            site_id,
            updates=updates,
        )
    except (
        service.ProjectNotFoundError,
        service.SiteNotFoundError,
        service.ArchivedProjectError,
        service.SiteDataConflictError,
        service.InvalidPhysicalStructureDataError,
    ) as exc:
        _raise_physical_structure_error(exc)


@router.patch(
    "/projects/{project_id}/sites/{site_id}/lifecycle",
    response_model=SiteRead,
)
def update_site_lifecycle(
    project_id: UUID,
    site_id: UUID,
    data: SiteLifecycleStatusUpdate,
    db: Session = Depends(get_db),
):
    try:
        return service.set_site_lifecycle_status(
            db,
            project_id,
            site_id,
            data.lifecycle_status,
        )
    except (
        service.ProjectNotFoundError,
        service.SiteNotFoundError,
        service.ArchivedProjectError,
        service.SiteDataConflictError,
        service.InvalidPhysicalStructureDataError,
    ) as exc:
        _raise_physical_structure_error(exc)


# ============================================================
# Building Endpoints
# ============================================================


@router.post(
    "/projects/{project_id}/buildings",
    response_model=BuildingRead,
    status_code=status.HTTP_201_CREATED,
)
def create_building(
    project_id: UUID,
    data: BuildingCreate,
    db: Session = Depends(get_db),
):
    try:
        return service.create_building(
            db,
            project_id,
            **data.model_dump(),
        )
    except (
        service.ProjectNotFoundError,
        service.ArchivedProjectError,
        service.BuildingDataConflictError,
        service.InvalidPhysicalStructureDataError,
        service.BuildingNotFoundError,
        service.InvalidHierarchyError,
        service.HierarchyCycleError,
        service.SiteNotFoundError,
    ) as exc:
        _raise_physical_structure_error(exc)


@router.get(
    "/projects/{project_id}/buildings",
    response_model=list[BuildingRead],
)
def list_buildings(
    project_id: UUID,
    include_inactive: bool = Query(default=True),
    db: Session = Depends(get_db),
):
    try:
        return service.list_buildings(
            db,
            project_id,
            include_inactive=include_inactive,
        )
    except service.ProjectNotFoundError as exc:
        _raise_physical_structure_error(exc)


@router.get(
    "/projects/{project_id}/buildings/{building_id}",
    response_model=BuildingRead,
)
def get_building(
    project_id: UUID,
    building_id: UUID,
    db: Session = Depends(get_db),
):
    try:
        return service.get_building(
            db,
            project_id,
            building_id,
        )
    except service.BuildingNotFoundError as exc:
        _raise_physical_structure_error(exc)


@router.patch(
    "/projects/{project_id}/buildings/{building_id}",
    response_model=BuildingRead,
)
def update_building(
    project_id: UUID,
    building_id: UUID,
    data: BuildingUpdate,
    db: Session = Depends(get_db),
):
    updates = data.model_dump(exclude_unset=True)

    if not updates:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="At least one field must be provided.",
        )

    try:
        return service.update_building(
            db,
            project_id,
            building_id,
            updates=updates,
        )
    except (
        service.ProjectNotFoundError,
        service.BuildingNotFoundError,
        service.ArchivedProjectError,
        service.BuildingDataConflictError,
        service.InvalidPhysicalStructureDataError,
        service.InvalidHierarchyError,
        service.HierarchyCycleError,
        service.SiteNotFoundError,
    ) as exc:
        _raise_physical_structure_error(exc)


@router.patch(
    "/projects/{project_id}/buildings/{building_id}/lifecycle",
    response_model=BuildingRead,
)
def update_building_lifecycle(
    project_id: UUID,
    building_id: UUID,
    data: BuildingLifecycleStatusUpdate,
    db: Session = Depends(get_db),
):
    try:
        return service.set_building_lifecycle_status(
            db,
            project_id,
            building_id,
            data.lifecycle_status,
        )
    except (
        service.ProjectNotFoundError,
        service.BuildingNotFoundError,
        service.ArchivedProjectError,
        service.BuildingDataConflictError,
        service.InvalidPhysicalStructureDataError,
    ) as exc:
        _raise_physical_structure_error(exc)


# ============================================================
# Level Endpoints
# ============================================================


@router.post(
    "/projects/{project_id}/buildings/{building_id}/levels",
    response_model=LevelRead,
    status_code=status.HTTP_201_CREATED,
)
def create_level(
    project_id: UUID,
    building_id: UUID,
    data: LevelCreate,
    db: Session = Depends(get_db),
):
    try:
        return service.create_level(
            db,
            project_id,
            building_id,
            **data.model_dump(),
        )
    except (
        service.ProjectNotFoundError,
        service.BuildingNotFoundError,
        service.LevelNotFoundError,
        service.ArchivedProjectError,
        service.LevelDataConflictError,
        service.InvalidPhysicalStructureDataError,
        service.HierarchyCycleError,
    ) as exc:
        _raise_physical_structure_error(exc)


@router.get(
    "/projects/{project_id}/buildings/{building_id}/levels",
    response_model=list[LevelRead],
)
def list_levels(
    project_id: UUID,
    building_id: UUID,
    include_inactive: bool = Query(default=True),
    db: Session = Depends(get_db),
):
    try:
        return service.list_levels(
            db,
            project_id,
            building_id,
            include_inactive=include_inactive,
        )
    except (
        service.ProjectNotFoundError,
        service.BuildingNotFoundError,
    ) as exc:
        _raise_physical_structure_error(exc)


@router.get(
    "/projects/{project_id}/buildings/{building_id}/levels/{level_id}",
    response_model=LevelRead,
)
def get_level(
    project_id: UUID,
    building_id: UUID,
    level_id: UUID,
    db: Session = Depends(get_db),
):
    try:
        service.get_building(
            db,
            project_id,
            building_id,
        )
        return service.get_level(
            db,
            building_id,
            level_id,
        )
    except (
        service.ProjectNotFoundError,
        service.BuildingNotFoundError,
        service.LevelNotFoundError,
    ) as exc:
        _raise_physical_structure_error(exc)


@router.patch(
    "/projects/{project_id}/buildings/{building_id}/levels/{level_id}",
    response_model=LevelRead,
)
def update_level(
    project_id: UUID,
    building_id: UUID,
    level_id: UUID,
    data: LevelUpdate,
    db: Session = Depends(get_db),
):
    updates = data.model_dump(exclude_unset=True)

    if not updates:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="At least one field must be provided.",
        )

    try:
        return service.update_level(
            db,
            project_id,
            building_id,
            level_id,
            updates=updates,
        )
    except (
        service.ProjectNotFoundError,
        service.BuildingNotFoundError,
        service.LevelNotFoundError,
        service.ArchivedProjectError,
        service.LevelDataConflictError,
        service.InvalidPhysicalStructureDataError,
        service.HierarchyCycleError,
    ) as exc:
        _raise_physical_structure_error(exc)


@router.patch(
    "/projects/{project_id}/buildings/{building_id}/levels/{level_id}/lifecycle",
    response_model=LevelRead,
)
def update_level_lifecycle(
    project_id: UUID,
    building_id: UUID,
    level_id: UUID,
    data: LevelLifecycleStatusUpdate,
    db: Session = Depends(get_db),
):
    try:
        return service.set_level_lifecycle_status(
            db,
            project_id,
            building_id,
            level_id,
            data.lifecycle_status,
        )
    except (
        service.ProjectNotFoundError,
        service.BuildingNotFoundError,
        service.LevelNotFoundError,
        service.ArchivedProjectError,
        service.LevelDataConflictError,
        service.InvalidPhysicalStructureDataError,
        service.HierarchyCycleError,
    ) as exc:
        _raise_physical_structure_error(exc)


# ============================================================
# Vertical Datum Endpoints
# ============================================================


@router.post(
    "/projects/{project_id}/vertical-datums",
    response_model=VerticalDatumRead,
    status_code=status.HTTP_201_CREATED,
)
def create_vertical_datum(
    project_id: UUID,
    data: VerticalDatumCreate,
    db: Session = Depends(get_db),
):
    try:
        return service.create_vertical_datum(
            db,
            project_id,
            **data.model_dump(),
        )
    except (
        service.ProjectNotFoundError,
        service.ArchivedProjectError,
        service.VerticalDatumDataConflictError,
        service.InvalidPhysicalStructureDataError,
    ) as exc:
        _raise_physical_structure_error(exc)


@router.get(
    "/projects/{project_id}/vertical-datums",
    response_model=list[VerticalDatumRead],
)
def list_vertical_datums(
    project_id: UUID,
    db: Session = Depends(get_db),
):
    try:
        return service.list_vertical_datums(
            db,
            project_id,
        )
    except service.ProjectNotFoundError as exc:
        _raise_physical_structure_error(exc)


@router.get(
    "/projects/{project_id}/vertical-datums/{vertical_datum_id}",
    response_model=VerticalDatumRead,
)
def get_vertical_datum(
    project_id: UUID,
    vertical_datum_id: UUID,
    db: Session = Depends(get_db),
):
    try:
        return service.get_vertical_datum(
            db,
            project_id,
            vertical_datum_id,
        )
    except service.VerticalDatumNotFoundError as exc:
        _raise_physical_structure_error(exc)


@router.patch(
    "/projects/{project_id}/vertical-datums/{vertical_datum_id}",
    response_model=VerticalDatumRead,
)
def update_vertical_datum(
    project_id: UUID,
    vertical_datum_id: UUID,
    data: VerticalDatumUpdate,
    db: Session = Depends(get_db),
):
    try:
        return service.update_vertical_datum(
            db,
            project_id,
            vertical_datum_id,
            updates=data.model_dump(exclude_unset=True),
        )
    except (
        service.ProjectNotFoundError,
        service.VerticalDatumNotFoundError,
        service.ArchivedProjectError,
        service.VerticalDatumDataConflictError,
        service.InvalidPhysicalStructureDataError,
    ) as exc:
        _raise_physical_structure_error(exc)


# ============================================================
# Level Elevation Endpoints
# ============================================================


@router.post(
    "/projects/{project_id}/buildings/{building_id}/levels/{level_id}/elevations",
    response_model=LevelElevationRead,
    status_code=status.HTTP_201_CREATED,
)
def create_level_elevation(
    project_id: UUID,
    building_id: UUID,
    level_id: UUID,
    data: LevelElevationCreate,
    db: Session = Depends(get_db),
):
    try:
        return service.create_level_elevation(
            db,
            project_id,
            building_id,
            level_id,
            **data.model_dump(),
        )
    except (
        service.ProjectNotFoundError,
        service.BuildingNotFoundError,
        service.LevelNotFoundError,
        service.VerticalDatumNotFoundError,
        service.ArchivedProjectError,
        service.LevelElevationDataConflictError,
        service.InvalidPhysicalStructureDataError,
    ) as exc:
        _raise_physical_structure_error(exc)


@router.get(
    "/projects/{project_id}/buildings/{building_id}/levels/{level_id}/elevations",
    response_model=list[LevelElevationRead],
)
def list_level_elevations(
    project_id: UUID,
    building_id: UUID,
    level_id: UUID,
    db: Session = Depends(get_db),
):
    try:
        return service.list_level_elevations(
            db,
            project_id,
            building_id,
            level_id,
        )
    except (
        service.ProjectNotFoundError,
        service.BuildingNotFoundError,
        service.LevelNotFoundError,
    ) as exc:
        _raise_physical_structure_error(exc)


@router.get(
    "/projects/{project_id}/buildings/{building_id}/levels/{level_id}/elevations/{elevation_id}",
    response_model=LevelElevationRead,
)
def get_level_elevation(
    project_id: UUID,
    building_id: UUID,
    level_id: UUID,
    elevation_id: UUID,
    db: Session = Depends(get_db),
):
    try:
        return service.get_level_elevation(
            db,
            project_id,
            building_id,
            level_id,
            elevation_id,
        )
    except (
        service.ProjectNotFoundError,
        service.BuildingNotFoundError,
        service.LevelNotFoundError,
        service.LevelElevationNotFoundError,
        service.InvalidPhysicalStructureDataError,
    ) as exc:
        _raise_physical_structure_error(exc)


@router.patch(
    "/projects/{project_id}/buildings/{building_id}/levels/{level_id}/elevations/{elevation_id}",
    response_model=LevelElevationRead,
)
def update_level_elevation(
    project_id: UUID,
    building_id: UUID,
    level_id: UUID,
    elevation_id: UUID,
    data: LevelElevationUpdate,
    db: Session = Depends(get_db),
):
    updates = data.model_dump(exclude_unset=True)

    if not updates:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="At least one field must be provided.",
        )

    try:
        return service.update_level_elevation(
            db,
            project_id,
            building_id,
            level_id,
            elevation_id,
            updates=updates,
        )
    except (
        service.ProjectNotFoundError,
        service.BuildingNotFoundError,
        service.LevelNotFoundError,
        service.LevelElevationNotFoundError,
        service.VerticalDatumNotFoundError,
        service.ArchivedProjectError,
        service.LevelElevationDataConflictError,
        service.InvalidPhysicalStructureDataError,
    ) as exc:
        _raise_physical_structure_error(exc)


# ============================================================
# Level Height Endpoints
# ============================================================


@router.post(
    "/projects/{project_id}/buildings/{building_id}/levels/{level_id}/heights",
    response_model=LevelHeightRead,
    status_code=status.HTTP_201_CREATED,
)
def create_level_height(
    project_id: UUID,
    building_id: UUID,
    level_id: UUID,
    data: LevelHeightCreate,
    db: Session = Depends(get_db),
):
    try:
        return service.create_level_height(
            db,
            project_id,
            building_id,
            level_id,
            **data.model_dump(),
        )
    except (
        service.ProjectNotFoundError,
        service.BuildingNotFoundError,
        service.LevelNotFoundError,
        service.ArchivedProjectError,
        service.LevelHeightDataConflictError,
        service.InvalidPhysicalStructureDataError,
    ) as exc:
        _raise_physical_structure_error(exc)


@router.get(
    "/projects/{project_id}/buildings/{building_id}/levels/{level_id}/heights",
    response_model=list[LevelHeightRead],
)
def list_level_heights(
    project_id: UUID,
    building_id: UUID,
    level_id: UUID,
    db: Session = Depends(get_db),
):
    try:
        return service.list_level_heights(
            db,
            project_id,
            building_id,
            level_id,
        )
    except (
        service.ProjectNotFoundError,
        service.BuildingNotFoundError,
        service.LevelNotFoundError,
    ) as exc:
        _raise_physical_structure_error(exc)


@router.get(
    "/projects/{project_id}/buildings/{building_id}/levels/{level_id}/heights/{height_id}",
    response_model=LevelHeightRead,
)
def get_level_height(
    project_id: UUID,
    building_id: UUID,
    level_id: UUID,
    height_id: UUID,
    db: Session = Depends(get_db),
):
    try:
        return service.get_level_height(
            db,
            project_id,
            building_id,
            level_id,
            height_id,
        )
    except (
        service.ProjectNotFoundError,
        service.BuildingNotFoundError,
        service.LevelNotFoundError,
        service.LevelHeightNotFoundError,
    ) as exc:
        _raise_physical_structure_error(exc)


@router.patch(
    "/projects/{project_id}/buildings/{building_id}/levels/{level_id}/heights/{height_id}",
    response_model=LevelHeightRead,
)
def update_level_height(
    project_id: UUID,
    building_id: UUID,
    level_id: UUID,
    height_id: UUID,
    data: LevelHeightUpdate,
    db: Session = Depends(get_db),
):
    updates = data.model_dump(exclude_unset=True)

    if not updates:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="At least one field must be provided.",
        )

    try:
        return service.update_level_height(
            db,
            project_id,
            building_id,
            level_id,
            height_id,
            updates=updates,
        )
    except (
        service.ProjectNotFoundError,
        service.BuildingNotFoundError,
        service.LevelNotFoundError,
        service.LevelHeightNotFoundError,
        service.ArchivedProjectError,
        service.LevelHeightDataConflictError,
        service.InvalidPhysicalStructureDataError,
    ) as exc:
        _raise_physical_structure_error(exc)

from decimal import Decimal, InvalidOperation
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.modules.physical_structure.models import (
    LIFECYCLE_STATUSES,
    Building,
    Level,
    LevelElevation,
    LevelHeight,
    Site,
    VerticalDatum,
)
from app.modules.projects.models import Project

# ============================================================
# Domain Errors
# ============================================================


class PhysicalStructureError(Exception):
    pass


class ProjectNotFoundError(PhysicalStructureError):
    pass


class ArchivedProjectError(PhysicalStructureError):
    pass


class SiteNotFoundError(PhysicalStructureError):
    pass


class BuildingNotFoundError(PhysicalStructureError):
    pass


class LevelNotFoundError(PhysicalStructureError):
    pass


class VerticalDatumNotFoundError(PhysicalStructureError):
    pass


class VerticalDatumDataConflictError(PhysicalStructureError):
    pass


class LevelElevationNotFoundError(PhysicalStructureError):
    pass


class LevelElevationDataConflictError(PhysicalStructureError):
    pass


class InvalidPhysicalStructureDataError(PhysicalStructureError):
    pass


class InvalidHierarchyError(PhysicalStructureError):
    pass


class HierarchyCycleError(PhysicalStructureError):
    pass


def _is_positive_finite_number(value: object) -> bool:
    if isinstance(value, bool) or value is None:
        return False

    try:
        number = Decimal(str(value))
    except (InvalidOperation, TypeError, ValueError):
        return False

    return number.is_finite() and number > 0


# ============================================================
# Project Validation
# ============================================================


def get_editable_project(
    db: Session,
    project_id: UUID,
) -> Project:
    project = db.scalar(
        select(Project).where(Project.id == project_id).with_for_update()
    )

    if project is None:
        raise ProjectNotFoundError(f"Project '{project_id}' was not found.")

    if project.record_status == "ARCHIVED":
        raise ArchivedProjectError(
            "Archived projects cannot have their physical structure modified."
        )

    return project


# ============================================================
# Entity Retrieval
# ============================================================


def get_site(
    db: Session,
    project_id: UUID,
    site_id: UUID,
) -> Site:
    site = db.get(Site, site_id)

    if site is None or site.project_id != project_id:
        raise SiteNotFoundError(f"Site '{site_id}' was not found in this project.")

    return site


def get_building(
    db: Session,
    project_id: UUID,
    building_id: UUID,
) -> Building:
    building = db.get(Building, building_id)

    if building is None or building.project_id != project_id:
        raise BuildingNotFoundError(
            f"Building '{building_id}' was not found in this project."
        )

    return building


def get_level(
    db: Session,
    building_id: UUID,
    level_id: UUID,
) -> Level:
    level = db.get(Level, level_id)

    if level is None or level.building_id != building_id:
        raise LevelNotFoundError(f"Level '{level_id}' was not found in this building.")

    return level


# ============================================================
# Site Validation
# ============================================================


def validate_site_reference(
    db: Session,
    project_id: UUID,
    site_id: UUID | None,
) -> Site | None:
    if site_id is None:
        return None

    return get_site(db, project_id, site_id)


# ============================================================
# Building Hierarchy Validation
# ============================================================


def validate_building_hierarchy(
    db: Session,
    project_id: UUID,
    building_id: UUID | None,
    parent_building_id: UUID | None,
) -> None:
    if parent_building_id is None:
        return

    if building_id is not None and parent_building_id == building_id:
        raise HierarchyCycleError("A building cannot be its own parent.")

    visited: set[UUID] = set()
    current_id: UUID | None = parent_building_id

    while current_id is not None:
        if current_id in visited:
            raise HierarchyCycleError(
                "An existing cycle was detected in the building hierarchy."
            )

        if building_id is not None and current_id == building_id:
            raise HierarchyCycleError(
                "This operation would create a building hierarchy cycle."
            )

        visited.add(current_id)

        current = get_building(
            db,
            project_id,
            current_id,
        )

        current_id = current.parent_building_id


def validate_building_node_type(
    db: Session,
    project_id: UUID,
    node_type: str,
    parent_building_id: UUID | None,
) -> None:
    normalized_type = node_type.strip().upper()

    if normalized_type not in ("BUILDING", "SECTION"):
        raise InvalidPhysicalStructureDataError(
            "Building node type must be BUILDING or SECTION."
        )

    if normalized_type == "BUILDING":
        if parent_building_id is not None:
            raise InvalidPhysicalStructureDataError(
                "A BUILDING node cannot have a parent."
            )
        return

    if parent_building_id is None:
        raise InvalidPhysicalStructureDataError(
            "A SECTION node must belong to a BUILDING."
        )

    parent = get_building(
        db,
        project_id,
        parent_building_id,
    )

    if parent.node_type != "BUILDING":
        raise InvalidPhysicalStructureDataError(
            "A SECTION node can only have a BUILDING parent."
        )

    if parent.lifecycle_status != "ACTIVE":
        raise InvalidPhysicalStructureDataError(
            "A SECTION must belong to an ACTIVE BUILDING."
        )


# ============================================================
# Level Hierarchy Validation
# ============================================================


def validate_level_hierarchy(
    db: Session,
    building_id: UUID,
    level_id: UUID | None,
    parent_level_id: UUID | None,
) -> None:
    if parent_level_id is None:
        return

    if level_id is not None and parent_level_id == level_id:
        raise HierarchyCycleError("A level cannot be its own parent.")

    visited: set[UUID] = set()
    current_id: UUID | None = parent_level_id

    while current_id is not None:
        if current_id in visited:
            raise HierarchyCycleError(
                "An existing cycle was detected in the level hierarchy."
            )

        if level_id is not None and current_id == level_id:
            raise HierarchyCycleError(
                "This operation would create a level hierarchy cycle."
            )

        visited.add(current_id)

        current = get_level(
            db,
            building_id,
            current_id,
        )

        current_id = current.parent_level_id


def validate_active_level_ancestors(
    db: Session,
    building_id: UUID,
    parent_level_id: UUID | None,
) -> None:
    visited: set[UUID] = set()
    current_id = parent_level_id

    while current_id is not None:
        if current_id in visited:
            raise HierarchyCycleError("A cycle was detected in the level hierarchy.")

        visited.add(current_id)

        current = get_level(
            db,
            building_id,
            current_id,
        )

        if current.lifecycle_status != "ACTIVE":
            raise InvalidPhysicalStructureDataError(
                "All ancestor levels must be ACTIVE."
            )

        current_id = current.parent_level_id


# ============================================================
# Vertical Datum Validation
# ============================================================


def validate_vertical_datum(
    db: Session,
    project_id: UUID,
    vertical_datum_id: UUID | None,
    reference_type: str,
) -> VerticalDatum | None:
    if reference_type not in ("RELATIVE", "ABSOLUTE"):
        raise InvalidPhysicalStructureDataError(
            "Reference type must be RELATIVE or ABSOLUTE."
        )

    if reference_type == "ABSOLUTE" and vertical_datum_id is None:
        raise InvalidPhysicalStructureDataError(
            "Absolute elevations require a vertical datum."
        )

    if vertical_datum_id is None:
        return None

    datum = db.get(VerticalDatum, vertical_datum_id)

    if datum is None or datum.project_id != project_id:
        raise VerticalDatumNotFoundError(
            "The vertical datum does not belong to this project."
        )

    return datum


# ============================================================
# Level Elevation Validation
# ============================================================


def validate_level_elevation(
    db: Session,
    project_id: UUID,
    level_id: UUID,
    vertical_datum_id: UUID | None,
    reference_type: str,
) -> VerticalDatum | None:
    level = db.get(Level, level_id)

    if level is None:
        raise LevelNotFoundError(f"Level '{level_id}' was not found.")

    building = db.get(Building, level.building_id)

    if building is None or building.project_id != project_id:
        raise InvalidPhysicalStructureDataError(
            "The level does not belong to the specified project."
        )

    return validate_vertical_datum(
        db=db,
        project_id=project_id,
        vertical_datum_id=vertical_datum_id,
        reference_type=reference_type,
    )


# ============================================================
# ============================================================
# VERTICAL DATUM CRUD OPERATIONS
# ============================================================


def _commit_vertical_datum_change(db: Session) -> None:
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise VerticalDatumDataConflictError(
            "The vertical datum operation conflicts with existing database constraints."
        ) from exc
    except Exception:
        db.rollback()
        raise


def create_vertical_datum(
    db: Session,
    project_id: UUID,
    *,
    code: str,
    name: str,
    datum_type: str = "PROJECT_LOCAL",
    external_reference: str | None = None,
    description: str | None = None,
) -> VerticalDatum:
    get_editable_project(db, project_id)

    normalized_code = code.strip() if code else ""
    normalized_name = name.strip() if name else ""
    normalized_type = datum_type.strip().upper() if datum_type else ""

    if not normalized_code:
        raise InvalidPhysicalStructureDataError("Vertical datum code cannot be empty.")

    if not normalized_name:
        raise InvalidPhysicalStructureDataError("Vertical datum name cannot be empty.")

    allowed_types = {
        "PROJECT_LOCAL",
        "SURVEY_REFERENCE",
        "NATIONAL_REFERENCE",
        "OTHER",
    }

    if normalized_type not in allowed_types:
        raise InvalidPhysicalStructureDataError(
            f"Invalid vertical datum type: {normalized_type}"
        )

    datum = VerticalDatum(
        project_id=project_id,
        code=normalized_code,
        name=normalized_name,
        datum_type=normalized_type,
        external_reference=(
            external_reference.strip() or None
            if external_reference is not None
            else None
        ),
        description=description,
    )

    db.add(datum)
    _commit_vertical_datum_change(db)
    db.refresh(datum)

    return datum


def list_vertical_datums(
    db: Session,
    project_id: UUID,
) -> list[VerticalDatum]:
    if db.get(Project, project_id) is None:
        raise ProjectNotFoundError(f"Project '{project_id}' was not found.")

    statement = (
        select(VerticalDatum)
        .where(VerticalDatum.project_id == project_id)
        .order_by(VerticalDatum.code, VerticalDatum.id)
    )

    return list(db.scalars(statement).all())


def get_vertical_datum(
    db: Session,
    project_id: UUID,
    vertical_datum_id: UUID,
) -> VerticalDatum:
    datum = db.get(VerticalDatum, vertical_datum_id)

    if datum is None or datum.project_id != project_id:
        raise VerticalDatumNotFoundError(
            f"Vertical datum '{vertical_datum_id}' was not found in this project."
        )

    return datum


def update_vertical_datum(
    db: Session,
    project_id: UUID,
    vertical_datum_id: UUID,
    *,
    updates: dict,
) -> VerticalDatum:
    get_editable_project(db, project_id)

    datum = get_vertical_datum(
        db,
        project_id,
        vertical_datum_id,
    )

    allowed_fields = {
        "code",
        "name",
        "datum_type",
        "external_reference",
        "description",
    }

    unknown_fields = set(updates) - allowed_fields

    if unknown_fields:
        raise InvalidPhysicalStructureDataError(
            f"Unsupported vertical datum fields: {sorted(unknown_fields)}"
        )

    if not updates:
        raise InvalidPhysicalStructureDataError("At least one field must be provided.")

    normalized_updates = {}

    for field, value in updates.items():
        if field in ("code", "name"):
            if value is None:
                raise InvalidPhysicalStructureDataError(f"{field} cannot be null.")

            value = value.strip()

            if not value:
                raise InvalidPhysicalStructureDataError(f"{field} cannot be empty.")

        elif field == "datum_type":
            if value is None:
                raise InvalidPhysicalStructureDataError("Datum type cannot be null.")

            value = value.strip().upper()

            allowed_types = {
                "PROJECT_LOCAL",
                "SURVEY_REFERENCE",
                "NATIONAL_REFERENCE",
                "OTHER",
            }

            if value not in allowed_types:
                raise InvalidPhysicalStructureDataError(
                    f"Invalid vertical datum type: {value}"
                )

        elif field in ("external_reference", "description") and value is not None:
            value = value.strip() or None

        normalized_updates[field] = value

    # Check whether this datum is referenced by any elevation.
    is_referenced = (
        db.scalar(
            select(LevelElevation.id)
            .where(LevelElevation.vertical_datum_id == datum.id)
            .limit(1)
        )
        is not None
    )

    protected_fields = {
        "code",
        "datum_type",
        "external_reference",
    }

    if is_referenced:
        changed_protected_fields = [
            field
            for field in protected_fields
            if field in normalized_updates
            and normalized_updates[field] != getattr(datum, field)
        ]

        if changed_protected_fields:
            raise InvalidPhysicalStructureDataError(
                "Referenced vertical datum cannot change "
                "identity or reference-defining fields: "
                f"{sorted(changed_protected_fields)}"
            )

    for field, value in normalized_updates.items():
        setattr(datum, field, value)

    _commit_vertical_datum_change(db)
    db.refresh(datum)

    return datum


# SITE CRUD OPERATIONS
# ============================================================


class SiteDataConflictError(PhysicalStructureError):
    pass


def _commit_site_change(db: Session) -> None:
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise SiteDataConflictError(
            "The site operation conflicts with existing database constraints."
        ) from exc
    except Exception:
        db.rollback()
        raise


def create_site(
    db: Session,
    project_id: UUID,
    *,
    name: str,
    code: str | None = None,
    description: str | None = None,
) -> Site:
    get_editable_project(db, project_id)

    normalized_name = name.strip() if name else ""

    if not normalized_name:
        raise InvalidPhysicalStructureDataError("Site name cannot be empty.")

    normalized_code = code.strip() if code else None

    site = Site(
        project_id=project_id,
        name=normalized_name,
        code=normalized_code,
        description=description,
        lifecycle_status="ACTIVE",
    )

    db.add(site)
    _commit_site_change(db)
    db.refresh(site)

    return site


def list_sites(
    db: Session,
    project_id: UUID,
    *,
    include_inactive: bool = True,
) -> list[Site]:
    if db.get(Project, project_id) is None:
        raise ProjectNotFoundError(f"Project '{project_id}' was not found.")

    statement = select(Site).where(Site.project_id == project_id)

    if not include_inactive:
        statement = statement.where(Site.lifecycle_status == "ACTIVE")

    statement = statement.order_by(Site.name, Site.id)

    return list(db.scalars(statement).all())


def update_site(
    db: Session,
    project_id: UUID,
    site_id: UUID,
    *,
    updates: dict,
) -> Site:
    get_editable_project(db, project_id)

    site = get_site(db, project_id, site_id)

    allowed_fields = {
        "name",
        "code",
        "description",
    }

    unknown_fields = set(updates) - allowed_fields

    if unknown_fields:
        raise InvalidPhysicalStructureDataError(
            f"Unsupported site fields: {sorted(unknown_fields)}"
        )

    if "name" in updates:
        name = updates["name"]

        if not isinstance(name, str) or not name.strip():
            raise InvalidPhysicalStructureDataError("Site name cannot be empty.")

        site.name = name.strip()

    if "code" in updates:
        code = updates["code"]

        if code is not None and not isinstance(code, str):
            raise InvalidPhysicalStructureDataError(
                "Site code must be a string or null."
            )

        site.code = code.strip() or None if code is not None else None

    if "description" in updates:
        description = updates["description"]

        if description is not None and not isinstance(description, str):
            raise InvalidPhysicalStructureDataError(
                "Site description must be a string or null."
            )

        site.description = description

    _commit_site_change(db)
    db.refresh(site)

    return site


def set_site_lifecycle_status(
    db: Session,
    project_id: UUID,
    site_id: UUID,
    lifecycle_status: str,
) -> Site:
    get_editable_project(db, project_id)

    if lifecycle_status not in LIFECYCLE_STATUSES:
        raise InvalidPhysicalStructureDataError(
            f"Invalid lifecycle status: {lifecycle_status}"
        )

    site = get_site(db, project_id, site_id)

    site.lifecycle_status = lifecycle_status

    _commit_site_change(db)
    db.refresh(site)

    return site


# ============================================================
# BUILDING CRUD OPERATIONS
# ============================================================


class BuildingDataConflictError(PhysicalStructureError):
    pass


def _commit_building_change(db: Session) -> None:
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise BuildingDataConflictError(
            "The building operation conflicts with existing database constraints."
        ) from exc
    except Exception:
        db.rollback()
        raise


def create_building(
    db: Session,
    project_id: UUID,
    *,
    name: str,
    node_type: str = "BUILDING",
    code: str | None = None,
    site_id: UUID | None = None,
    parent_building_id: UUID | None = None,
    description: str | None = None,
) -> Building:
    get_editable_project(db, project_id)

    normalized_name = name.strip() if name else ""

    if not normalized_name:
        raise InvalidPhysicalStructureDataError("Building name cannot be empty.")

    normalized_type = node_type.strip().upper()

    validate_site_reference(db, project_id, site_id)

    validate_building_node_type(
        db,
        project_id,
        normalized_type,
        parent_building_id,
    )

    validate_building_hierarchy(
        db,
        project_id,
        None,
        parent_building_id,
    )

    building = Building(
        project_id=project_id,
        name=normalized_name,
        node_type=normalized_type,
        code=code.strip() or None if code else None,
        site_id=site_id,
        parent_building_id=parent_building_id,
        description=description,
        lifecycle_status="ACTIVE",
    )

    db.add(building)
    _commit_building_change(db)
    db.refresh(building)

    return building


def list_buildings(
    db: Session,
    project_id: UUID,
    *,
    include_inactive: bool = True,
) -> list[Building]:
    if db.get(Project, project_id) is None:
        raise ProjectNotFoundError(f"Project '{project_id}' was not found.")

    statement = select(Building).where(Building.project_id == project_id)

    if not include_inactive:
        statement = statement.where(Building.lifecycle_status == "ACTIVE")

    statement = statement.order_by(
        Building.parent_building_id,
        Building.name,
        Building.id,
    )

    return list(db.scalars(statement).all())


def update_building(
    db: Session,
    project_id: UUID,
    building_id: UUID,
    *,
    updates: dict,
) -> Building:
    get_editable_project(db, project_id)

    building = get_building(db, project_id, building_id)

    allowed_fields = {
        "name",
        "code",
        "description",
        "site_id",
        "parent_building_id",
    }

    unknown_fields = set(updates) - allowed_fields

    if unknown_fields:
        raise InvalidPhysicalStructureDataError(
            f"Unsupported building fields: {sorted(unknown_fields)}"
        )

    if not updates:
        raise InvalidPhysicalStructureDataError(
            "At least one building field must be provided."
        )

    if "name" in updates:
        name = updates["name"]

        if not isinstance(name, str) or not name.strip():
            raise InvalidPhysicalStructureDataError("Building name cannot be empty.")

        building.name = name.strip()

    if "code" in updates:
        code = updates["code"]

        if code is not None and not isinstance(code, str):
            raise InvalidPhysicalStructureDataError(
                "Building code must be a string or null."
            )

        building.code = code.strip() or None if code is not None else None

    if "description" in updates:
        description = updates["description"]

        if description is not None and not isinstance(description, str):
            raise InvalidPhysicalStructureDataError(
                "Building description must be a string or null."
            )

        building.description = description

    if "site_id" in updates:
        site_id = updates["site_id"]

        if site_id is not None and not isinstance(site_id, UUID):
            raise InvalidPhysicalStructureDataError(
                "Site ID must be a valid UUID or null."
            )

        validate_site_reference(db, project_id, site_id)
        building.site_id = site_id

    if "parent_building_id" in updates:
        parent_id = updates["parent_building_id"]

        if parent_id is not None and not isinstance(parent_id, UUID):
            raise InvalidPhysicalStructureDataError(
                "Parent building ID must be a valid UUID or null."
            )

        validate_building_node_type(
            db,
            project_id,
            building.node_type,
            parent_id,
        )

        validate_building_hierarchy(
            db,
            project_id,
            building.id,
            parent_id,
        )

        building.parent_building_id = parent_id

    _commit_building_change(db)
    db.refresh(building)

    return building


def set_building_lifecycle_status(
    db: Session,
    project_id: UUID,
    building_id: UUID,
    lifecycle_status: str,
) -> Building:
    get_editable_project(db, project_id)

    normalized_status = lifecycle_status.strip().upper()

    if normalized_status not in LIFECYCLE_STATUSES:
        raise InvalidPhysicalStructureDataError(
            f"Invalid lifecycle status: {lifecycle_status}"
        )

    building = get_building(db, project_id, building_id)

    if building.node_type == "BUILDING" and normalized_status in (
        "INACTIVE",
        "RETIRED",
    ):
        active_child_id = db.scalar(
            select(Building.id)
            .where(
                Building.project_id == project_id,
                Building.parent_building_id == building.id,
                Building.node_type == "SECTION",
                Building.lifecycle_status == "ACTIVE",
            )
            .limit(1)
        )

        if active_child_id is not None:
            raise InvalidPhysicalStructureDataError(
                "A BUILDING with active SECTION children cannot be "
                "deactivated or retired."
            )

    if (
        building.node_type == "SECTION"
        and normalized_status == "ACTIVE"
        and building.parent_building_id is not None
    ):
        parent = get_building(
            db,
            project_id,
            building.parent_building_id,
        )

        if parent.lifecycle_status != "ACTIVE":
            raise InvalidPhysicalStructureDataError(
                "A SECTION cannot be activated under an inactive BUILDING."
            )

    building.lifecycle_status = normalized_status

    _commit_building_change(db)
    db.refresh(building)

    return building


# ============================================================
# LEVEL CRUD OPERATIONS
# ============================================================


class LevelDataConflictError(PhysicalStructureError):
    pass


def _commit_level_change(db: Session) -> None:
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise LevelDataConflictError(
            "The level operation conflicts with existing database constraints."
        ) from exc
    except Exception:
        db.rollback()
        raise


def create_level(
    db: Session,
    project_id: UUID,
    building_id: UUID,
    *,
    name: str,
    code: str | None = None,
    level_type: str = "OTHER",
    composition_type: str = "ELEMENT",
    parent_level_id: UUID | None = None,
    sort_order: int = 0,
    description: str | None = None,
) -> Level:
    get_editable_project(db, project_id)
    building = get_building(db, project_id, building_id)

    if building.lifecycle_status != "ACTIVE":
        raise InvalidPhysicalStructureDataError(
            "Levels cannot be created under an inactive building."
        )

    normalized_name = name.strip() if name else ""

    if not normalized_name:
        raise InvalidPhysicalStructureDataError("Level name cannot be empty.")

    normalized_level_type = level_type.strip().upper()
    normalized_composition_type = composition_type.strip().upper()

    if normalized_level_type not in (
        "BASEMENT",
        "GROUND",
        "FLOOR",
        "ROOF",
        "MEZZANINE",
        "OTHER",
    ):
        raise InvalidPhysicalStructureDataError(f"Invalid level type: {level_type}")

    if normalized_composition_type not in ("ELEMENT", "PARTIAL", "COMPLEX"):
        raise InvalidPhysicalStructureDataError(
            f"Invalid composition type: {composition_type}"
        )

    if isinstance(sort_order, bool) or not isinstance(sort_order, int):
        raise InvalidPhysicalStructureDataError("Level sort order must be an integer.")

    if parent_level_id is not None:
        parent = get_level(
            db,
            building_id,
            parent_level_id,
        )

        if parent.lifecycle_status != "ACTIVE":
            raise InvalidPhysicalStructureDataError(
                "A level cannot be created under an inactive parent."
            )

    validate_level_hierarchy(
        db,
        building_id,
        None,
        parent_level_id,
    )

    validate_active_level_ancestors(
        db,
        building_id,
        parent_level_id,
    )

    level = Level(
        building_id=building_id,
        parent_level_id=parent_level_id,
        code=code.strip() or None if code else None,
        name=normalized_name,
        level_type=normalized_level_type,
        composition_type=normalized_composition_type,
        sort_order=sort_order,
        description=description,
        lifecycle_status="ACTIVE",
    )

    db.add(level)
    _commit_level_change(db)
    db.refresh(level)

    return level


def list_levels(
    db: Session,
    project_id: UUID,
    building_id: UUID,
    *,
    include_inactive: bool = True,
) -> list[Level]:
    get_building(db, project_id, building_id)

    statement = select(Level).where(Level.building_id == building_id)

    if not include_inactive:
        statement = statement.where(Level.lifecycle_status == "ACTIVE")

    statement = statement.order_by(
        Level.parent_level_id,
        Level.sort_order,
        Level.name,
        Level.id,
    )

    return list(db.scalars(statement).all())


def update_level(
    db: Session,
    project_id: UUID,
    building_id: UUID,
    level_id: UUID,
    *,
    updates: dict,
) -> Level:
    get_editable_project(db, project_id)
    get_building(db, project_id, building_id)

    level = get_level(
        db,
        building_id,
        level_id,
    )

    allowed_fields = {
        "name",
        "code",
        "description",
        "level_type",
        "composition_type",
        "parent_level_id",
        "sort_order",
    }

    unknown_fields = set(updates) - allowed_fields

    if unknown_fields:
        raise InvalidPhysicalStructureDataError(
            f"Unsupported level fields: {sorted(unknown_fields)}"
        )

    if not updates:
        raise InvalidPhysicalStructureDataError(
            "At least one level field must be provided."
        )

    if "name" in updates:
        name = updates["name"]

        if not isinstance(name, str) or not name.strip():
            raise InvalidPhysicalStructureDataError("Level name cannot be empty.")

        level.name = name.strip()

    if "code" in updates:
        code = updates["code"]

        if code is not None and not isinstance(code, str):
            raise InvalidPhysicalStructureDataError(
                "Level code must be a string or null."
            )

        level.code = code.strip() or None if code is not None else None

    if "description" in updates:
        description = updates["description"]

        if description is not None and not isinstance(description, str):
            raise InvalidPhysicalStructureDataError(
                "Level description must be a string or null."
            )

        level.description = description

    if "level_type" in updates:
        level_type = updates["level_type"]

        if not isinstance(level_type, str):
            raise InvalidPhysicalStructureDataError("Level type must be a string.")

        normalized_type = level_type.strip().upper()

        if normalized_type not in (
            "BASEMENT",
            "GROUND",
            "FLOOR",
            "ROOF",
            "MEZZANINE",
            "OTHER",
        ):
            raise InvalidPhysicalStructureDataError(f"Invalid level type: {level_type}")

        level.level_type = normalized_type

    if "composition_type" in updates:
        composition_type = updates["composition_type"]

        if not isinstance(composition_type, str):
            raise InvalidPhysicalStructureDataError(
                "Composition type must be a string."
            )

        normalized_type = composition_type.strip().upper()

        if normalized_type not in ("ELEMENT", "PARTIAL", "COMPLEX"):
            raise InvalidPhysicalStructureDataError(
                f"Invalid composition type: {composition_type}"
            )

        level.composition_type = normalized_type

    if "sort_order" in updates:
        sort_order = updates["sort_order"]

        if isinstance(sort_order, bool) or not isinstance(sort_order, int):
            raise InvalidPhysicalStructureDataError(
                "Level sort order must be an integer."
            )

        level.sort_order = sort_order

    if "parent_level_id" in updates:
        parent_id = updates["parent_level_id"]

        if parent_id is not None and not isinstance(parent_id, UUID):
            raise InvalidPhysicalStructureDataError(
                "Parent level ID must be a valid UUID or null."
            )

        validate_level_hierarchy(
            db,
            building_id,
            level.id,
            parent_id,
        )

        validate_active_level_ancestors(
            db,
            building_id,
            parent_id,
        )

        level.parent_level_id = parent_id

    _commit_level_change(db)
    db.refresh(level)

    return level


def set_level_lifecycle_status(
    db: Session,
    project_id: UUID,
    building_id: UUID,
    level_id: UUID,
    lifecycle_status: str,
) -> Level:
    get_editable_project(db, project_id)
    get_building(db, project_id, building_id)

    normalized_status = lifecycle_status.strip().upper()

    if normalized_status not in LIFECYCLE_STATUSES:
        raise InvalidPhysicalStructureDataError(
            f"Invalid lifecycle status: {lifecycle_status}"
        )

    level = get_level(
        db,
        building_id,
        level_id,
    )

    if normalized_status in ("INACTIVE", "RETIRED"):
        all_levels = list(
            db.scalars(select(Level).where(Level.building_id == building_id)).all()
        )

        children_by_parent: dict[UUID, list[Level]] = {}

        for item in all_levels:
            if item.parent_level_id is not None:
                children_by_parent.setdefault(
                    item.parent_level_id,
                    [],
                ).append(item)

        pending = list(children_by_parent.get(level.id, []))
        visited: set[UUID] = set()

        while pending:
            child = pending.pop()

            if child.id in visited:
                continue

            visited.add(child.id)

            if child.lifecycle_status == "ACTIVE":
                raise InvalidPhysicalStructureDataError(
                    "A level with active descendants cannot be deactivated or retired."
                )

            pending.extend(children_by_parent.get(child.id, []))

    if normalized_status == "ACTIVE":
        validate_active_level_ancestors(
            db,
            building_id,
            level.parent_level_id,
        )

    level.lifecycle_status = normalized_status

    _commit_level_change(db)
    db.refresh(level)

    return level


# ============================================================
# LEVEL ELEVATION CRUD OPERATIONS
# ============================================================


def _commit_level_elevation_change(db: Session) -> None:
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise LevelElevationDataConflictError(
            "The level elevation operation conflicts with "
            "existing database constraints."
        ) from exc
    except Exception:
        db.rollback()
        raise


def get_level_elevation(
    db: Session,
    project_id: UUID,
    building_id: UUID,
    level_id: UUID,
    elevation_id: UUID,
) -> LevelElevation:
    get_building(db, project_id, building_id)
    get_level(db, building_id, level_id)

    elevation = db.scalar(
        select(LevelElevation).where(
            LevelElevation.id == elevation_id,
            LevelElevation.level_id == level_id,
        )
    )

    if elevation is None:
        raise LevelElevationNotFoundError(
            "Level elevation was not found in the specified level."
        )

    return elevation


def create_level_elevation(
    db: Session,
    project_id: UUID,
    building_id: UUID,
    level_id: UUID,
    *,
    elevation_type: str,
    reference_type: str,
    value,
    unit: str = "m",
    vertical_datum_id: UUID | None = None,
    context_code: str | None = None,
    description: str | None = None,
) -> LevelElevation:
    get_editable_project(db, project_id)
    get_building(db, project_id, building_id)
    get_level(db, building_id, level_id)

    normalized_type = elevation_type.strip().upper()
    normalized_reference = reference_type.strip().upper()
    normalized_unit = unit.strip()

    if normalized_type not in ("SSL", "FFL", "OTHER"):
        raise InvalidPhysicalStructureDataError("Invalid elevation type.")

    if normalized_reference not in ("RELATIVE", "ABSOLUTE"):
        raise InvalidPhysicalStructureDataError("Invalid reference type.")

    if not normalized_unit:
        raise InvalidPhysicalStructureDataError("Elevation unit cannot be empty.")

    validate_level_elevation(
        db,
        project_id,
        level_id,
        vertical_datum_id,
        normalized_reference,
    )

    elevation = LevelElevation(
        level_id=level_id,
        vertical_datum_id=vertical_datum_id,
        elevation_type=normalized_type,
        reference_type=normalized_reference,
        value=value,
        unit=normalized_unit,
        context_code=context_code.strip() or None if context_code is not None else None,
        description=description,
    )

    db.add(elevation)
    _commit_level_elevation_change(db)
    db.refresh(elevation)

    return elevation


def list_level_elevations(
    db: Session,
    project_id: UUID,
    building_id: UUID,
    level_id: UUID,
) -> list[LevelElevation]:
    get_building(db, project_id, building_id)
    get_level(db, building_id, level_id)

    return list(
        db.scalars(
            select(LevelElevation)
            .where(LevelElevation.level_id == level_id)
            .order_by(
                LevelElevation.elevation_type,
                LevelElevation.context_code,
                LevelElevation.id,
            )
        ).all()
    )


def update_level_elevation(
    db: Session,
    project_id: UUID,
    building_id: UUID,
    level_id: UUID,
    elevation_id: UUID,
    *,
    updates: dict,
) -> LevelElevation:
    get_editable_project(db, project_id)

    elevation = get_level_elevation(
        db,
        project_id,
        building_id,
        level_id,
        elevation_id,
    )

    allowed_fields = {
        "elevation_type",
        "reference_type",
        "value",
        "unit",
        "vertical_datum_id",
        "context_code",
        "description",
    }

    unknown_fields = set(updates) - allowed_fields

    if unknown_fields:
        raise InvalidPhysicalStructureDataError(
            f"Unsupported elevation fields: {sorted(unknown_fields)}"
        )

    if not updates:
        raise InvalidPhysicalStructureDataError("At least one field must be provided.")

    effective_type = updates.get(
        "elevation_type",
        elevation.elevation_type,
    )
    effective_reference = updates.get(
        "reference_type",
        elevation.reference_type,
    )
    effective_datum_id = updates.get(
        "vertical_datum_id",
        elevation.vertical_datum_id,
    )
    effective_unit = updates.get("unit", elevation.unit)

    if not isinstance(effective_type, str):
        raise InvalidPhysicalStructureDataError("Invalid elevation type.")

    if not isinstance(effective_reference, str):
        raise InvalidPhysicalStructureDataError("Invalid reference type.")

    effective_type = effective_type.strip().upper()
    effective_reference = effective_reference.strip().upper()

    if effective_type not in ("SSL", "FFL", "OTHER"):
        raise InvalidPhysicalStructureDataError("Invalid elevation type.")

    if effective_reference not in ("RELATIVE", "ABSOLUTE"):
        raise InvalidPhysicalStructureDataError("Invalid reference type.")

    if not isinstance(effective_unit, str) or not effective_unit.strip():
        raise InvalidPhysicalStructureDataError("Elevation unit cannot be empty.")

    validate_level_elevation(
        db,
        project_id,
        level_id,
        effective_datum_id,
        effective_reference,
    )

    for field, value in updates.items():
        if field in ("elevation_type", "reference_type"):
            value = value.strip().upper()
        elif field == "unit":
            value = value.strip()
        elif field == "context_code" or field == "description":
            value = value.strip() or None if value is not None else None

        setattr(elevation, field, value)

    _commit_level_elevation_change(db)
    db.refresh(elevation)

    return elevation


# ============================================================
# Level Height Domain Errors
# ============================================================


class LevelHeightNotFoundError(PhysicalStructureError):
    pass


class LevelHeightDataConflictError(PhysicalStructureError):
    pass


# ============================================================
# Level Height CRUD
# ============================================================


def _commit_level_height_change(db: Session) -> None:
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise LevelHeightDataConflictError(
            "The level height operation conflicts with existing database constraints."
        ) from exc
    except Exception:
        db.rollback()
        raise


def get_level_height(
    db: Session,
    project_id: UUID,
    building_id: UUID,
    level_id: UUID,
    height_id: UUID,
) -> LevelHeight:
    get_building(db, project_id, building_id)
    get_level(db, building_id, level_id)

    height = db.scalar(
        select(LevelHeight).where(
            LevelHeight.id == height_id,
            LevelHeight.level_id == level_id,
        )
    )

    if height is None:
        raise LevelHeightNotFoundError(
            "Level height was not found in the specified level."
        )

    return height


def create_level_height(
    db: Session,
    project_id: UUID,
    building_id: UUID,
    level_id: UUID,
    *,
    height_type: str,
    value,
    unit: str = "m",
    description: str | None = None,
) -> LevelHeight:
    get_editable_project(db, project_id)
    get_building(db, project_id, building_id)
    get_level(db, building_id, level_id)

    if not isinstance(height_type, str):
        raise InvalidPhysicalStructureDataError("Invalid height type.")

    normalized_type = height_type.strip().upper()

    if normalized_type not in ("GROSS_HEIGHT", "NET_HEIGHT", "OTHER"):
        raise InvalidPhysicalStructureDataError("Invalid height type.")

    if not _is_positive_finite_number(value):
        raise InvalidPhysicalStructureDataError(
            "Height value must be a positive finite number."
        )

    if not isinstance(unit, str) or not unit.strip():
        raise InvalidPhysicalStructureDataError("Height unit cannot be empty.")

    height = LevelHeight(
        level_id=level_id,
        height_type=normalized_type,
        value=value,
        unit=unit.strip(),
        description=(description.strip() or None if description is not None else None),
    )

    db.add(height)
    _commit_level_height_change(db)
    db.refresh(height)

    return height


def list_level_heights(
    db: Session,
    project_id: UUID,
    building_id: UUID,
    level_id: UUID,
) -> list[LevelHeight]:
    get_building(db, project_id, building_id)
    get_level(db, building_id, level_id)

    return list(
        db.scalars(
            select(LevelHeight)
            .where(LevelHeight.level_id == level_id)
            .order_by(
                LevelHeight.height_type,
                LevelHeight.id,
            )
        ).all()
    )


def update_level_height(
    db: Session,
    project_id: UUID,
    building_id: UUID,
    level_id: UUID,
    height_id: UUID,
    *,
    updates: dict,
) -> LevelHeight:
    get_editable_project(db, project_id)

    height = get_level_height(
        db,
        project_id,
        building_id,
        level_id,
        height_id,
    )

    allowed_fields = {
        "height_type",
        "value",
        "unit",
        "description",
    }

    unknown_fields = set(updates) - allowed_fields

    if unknown_fields:
        raise InvalidPhysicalStructureDataError(
            f"Unsupported height fields: {sorted(unknown_fields)}"
        )

    if not updates:
        raise InvalidPhysicalStructureDataError("At least one field must be provided.")

    effective_type = updates.get("height_type", height.height_type)
    effective_value = updates.get("value", height.value)
    effective_unit = updates.get("unit", height.unit)

    if not isinstance(effective_type, str):
        raise InvalidPhysicalStructureDataError("Invalid height type.")

    effective_type = effective_type.strip().upper()

    if effective_type not in ("GROSS_HEIGHT", "NET_HEIGHT", "OTHER"):
        raise InvalidPhysicalStructureDataError("Invalid height type.")

    if not _is_positive_finite_number(effective_value):
        raise InvalidPhysicalStructureDataError(
            "Height value must be a positive finite number."
        )

    if not isinstance(effective_unit, str) or not effective_unit.strip():
        raise InvalidPhysicalStructureDataError("Height unit cannot be empty.")

    for field, value in updates.items():
        if field == "height_type":
            if not isinstance(value, str):
                raise InvalidPhysicalStructureDataError("Invalid height type.")
            value = value.strip().upper()
        elif field == "unit":
            value = value.strip()
        elif field == "description":
            value = value.strip() or None if value is not None else None

        setattr(height, field, value)

    _commit_level_height_change(db)
    db.refresh(height)

    return height

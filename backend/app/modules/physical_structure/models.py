import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.types import Uuid

from app.db.base import Base

# ============================================================
# Shared Timestamp Mixin
# ============================================================


class TimestampMixin:
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )


# ============================================================
# Lifecycle Status
# ============================================================

LIFECYCLE_STATUSES = (
    "ACTIVE",
    "INACTIVE",
    "RETIRED",
)


# ============================================================
# Site
# ============================================================


class Site(TimestampMixin, Base):
    __tablename__ = "sites"

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )

    project_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("projects.id", ondelete="RESTRICT"),
        nullable=False,
    )

    code: Mapped[str | None] = mapped_column(
        String(50),
        nullable=True,
    )

    name: Mapped[str] = mapped_column(
        String(200),
        nullable=False,
    )

    description: Mapped[str | None] = mapped_column(Text)

    lifecycle_status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="ACTIVE",
        server_default=text("'ACTIVE'"),
    )

    __table_args__ = (
        CheckConstraint(
            "lifecycle_status IN ('ACTIVE', 'INACTIVE', 'RETIRED')",
            name="ck_sites_lifecycle_status",
        ),
        CheckConstraint(
            "length(trim(name)) > 0",
            name="ck_sites_name_not_empty",
        ),
        UniqueConstraint(
            "project_id",
            "id",
            name="uq_sites_project_id_id",
        ),
        Index("ix_sites_project_id", "project_id"),
        Index("ix_sites_lifecycle_status", "lifecycle_status"),
        Index(
            "uq_sites_project_code",
            "project_id",
            "code",
            unique=True,
            postgresql_where=text("code IS NOT NULL"),
        ),
    )


# ============================================================
# Building
# ============================================================


class Building(TimestampMixin, Base):
    __tablename__ = "buildings"

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )

    project_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("projects.id", ondelete="RESTRICT"),
        nullable=False,
    )

    site_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        nullable=True,
    )

    parent_building_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        nullable=True,
    )

    code: Mapped[str | None] = mapped_column(
        String(50),
        nullable=True,
    )

    name: Mapped[str] = mapped_column(
        String(200),
        nullable=False,
    )

    node_type: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
        default="BUILDING",
        server_default=text("'BUILDING'"),
    )

    description: Mapped[str | None] = mapped_column(Text)

    lifecycle_status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="ACTIVE",
        server_default=text("'ACTIVE'"),
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["project_id", "site_id"],
            ["sites.project_id", "sites.id"],
            name="fk_buildings_site_same_project",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["project_id", "parent_building_id"],
            ["buildings.project_id", "buildings.id"],
            name="fk_buildings_parent_same_project",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            "parent_building_id IS NULL OR parent_building_id != id",
            name="ck_buildings_not_own_parent",
        ),
        CheckConstraint(
            "node_type IN ('BUILDING', 'SECTION')",
            name="ck_buildings_node_type",
        ),
        CheckConstraint(
            "lifecycle_status IN ('ACTIVE', 'INACTIVE', 'RETIRED')",
            name="ck_buildings_lifecycle_status",
        ),
        CheckConstraint(
            "length(trim(name)) > 0",
            name="ck_buildings_name_not_empty",
        ),
        UniqueConstraint(
            "project_id",
            "id",
            name="uq_buildings_project_id_id",
        ),
        Index("ix_buildings_project_id", "project_id"),
        Index("ix_buildings_site_id", "site_id"),
        Index("ix_buildings_parent_id", "parent_building_id"),
        Index("ix_buildings_lifecycle_status", "lifecycle_status"),
        Index(
            "uq_buildings_project_code",
            "project_id",
            "code",
            unique=True,
            postgresql_where=text("code IS NOT NULL"),
        ),
    )


# ============================================================
# Level
# ============================================================


class Level(TimestampMixin, Base):
    __tablename__ = "levels"

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )

    building_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("buildings.id", ondelete="RESTRICT"),
        nullable=False,
    )

    parent_level_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        nullable=True,
    )

    code: Mapped[str | None] = mapped_column(
        String(50),
        nullable=True,
    )

    name: Mapped[str] = mapped_column(
        String(200),
        nullable=False,
    )

    level_type: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
        default="OTHER",
        server_default=text("'OTHER'"),
    )

    composition_type: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
        default="ELEMENT",
        server_default=text("'ELEMENT'"),
    )

    sort_order: Mapped[int] = mapped_column(
        nullable=False,
        default=0,
        server_default=text("0"),
    )

    description: Mapped[str | None] = mapped_column(Text)

    lifecycle_status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="ACTIVE",
        server_default=text("'ACTIVE'"),
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["building_id", "parent_level_id"],
            ["levels.building_id", "levels.id"],
            name="fk_levels_parent_same_building",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            "parent_level_id IS NULL OR parent_level_id != id",
            name="ck_levels_not_own_parent",
        ),
        CheckConstraint(
            "level_type IN "
            "('BASEMENT', 'GROUND', 'FLOOR', 'ROOF', "
            "'MEZZANINE', 'OTHER')",
            name="ck_levels_level_type",
        ),
        CheckConstraint(
            "composition_type IN ('ELEMENT', 'PARTIAL', 'COMPLEX')",
            name="ck_levels_composition_type",
        ),
        CheckConstraint(
            "lifecycle_status IN ('ACTIVE', 'INACTIVE', 'RETIRED')",
            name="ck_levels_lifecycle_status",
        ),
        CheckConstraint(
            "length(trim(name)) > 0",
            name="ck_levels_name_not_empty",
        ),
        UniqueConstraint(
            "building_id",
            "id",
            name="uq_levels_building_id_id",
        ),
        Index("ix_levels_building_id", "building_id"),
        Index("ix_levels_parent_id", "parent_level_id"),
        Index("ix_levels_sort_order", "building_id", "sort_order"),
        Index("ix_levels_lifecycle_status", "lifecycle_status"),
        Index(
            "uq_levels_building_code",
            "building_id",
            "code",
            unique=True,
            postgresql_where=text("code IS NOT NULL"),
        ),
    )


# ============================================================
# Vertical Datum
# ============================================================


class VerticalDatum(TimestampMixin, Base):
    __tablename__ = "vertical_datums"

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )

    project_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("projects.id", ondelete="RESTRICT"),
        nullable=False,
    )

    code: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
    )

    name: Mapped[str] = mapped_column(
        String(200),
        nullable=False,
    )

    datum_type: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
        default="PROJECT_LOCAL",
        server_default=text("'PROJECT_LOCAL'"),
    )

    external_reference: Mapped[str | None] = mapped_column(
        String(200),
    )

    description: Mapped[str | None] = mapped_column(Text)

    __table_args__ = (
        CheckConstraint(
            "datum_type IN "
            "('PROJECT_LOCAL', 'SURVEY_REFERENCE', "
            "'NATIONAL_REFERENCE', 'OTHER')",
            name="ck_vertical_datums_type",
        ),
        CheckConstraint(
            "length(trim(code)) > 0",
            name="ck_vertical_datums_code_not_empty",
        ),
        CheckConstraint(
            "length(trim(name)) > 0",
            name="ck_vertical_datums_name_not_empty",
        ),
        UniqueConstraint(
            "project_id",
            "id",
            name="uq_vertical_datums_project_id_id",
        ),
        UniqueConstraint(
            "project_id",
            "code",
            name="uq_vertical_datums_project_code",
        ),
        Index("ix_vertical_datums_project_id", "project_id"),
    )


# ============================================================
# Level Elevation
# ============================================================


class LevelElevation(TimestampMixin, Base):
    __tablename__ = "level_elevations"

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )

    level_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("levels.id", ondelete="RESTRICT"),
        nullable=False,
    )

    vertical_datum_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("vertical_datums.id", ondelete="RESTRICT"),
        nullable=True,
    )

    elevation_type: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
    )

    reference_type: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
    )

    value: Mapped[Decimal] = mapped_column(
        Numeric(14, 4),
        nullable=False,
    )

    unit: Mapped[str] = mapped_column(
        String(10),
        nullable=False,
        default="m",
        server_default=text("'m'"),
    )

    context_code: Mapped[str | None] = mapped_column(
        String(50),
        nullable=True,
    )

    description: Mapped[str | None] = mapped_column(Text)

    __table_args__ = (
        CheckConstraint(
            "elevation_type IN ('SSL', 'FFL', 'OTHER')",
            name="ck_level_elevations_type",
        ),
        CheckConstraint(
            "reference_type IN ('RELATIVE', 'ABSOLUTE')",
            name="ck_level_elevations_reference_type",
        ),
        CheckConstraint(
            "reference_type != 'ABSOLUTE' OR vertical_datum_id IS NOT NULL",
            name="ck_level_elevations_absolute_requires_datum",
        ),
        CheckConstraint(
            "length(trim(unit)) > 0",
            name="ck_level_elevations_unit_not_empty",
        ),
        Index("ix_level_elevations_level_id", "level_id"),
        Index(
            "ix_level_elevations_datum_id",
            "vertical_datum_id",
        ),
        Index(
            "ix_level_elevations_lookup",
            "level_id",
            "elevation_type",
            "context_code",
        ),
    )


# ============================================================
# Level Height
# ============================================================


class LevelHeight(TimestampMixin, Base):
    __tablename__ = "level_heights"

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )

    level_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("levels.id", ondelete="RESTRICT"),
        nullable=False,
    )

    height_type: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
    )

    value: Mapped[Decimal] = mapped_column(
        Numeric(14, 4),
        nullable=False,
    )

    unit: Mapped[str] = mapped_column(
        String(10),
        nullable=False,
        default="m",
        server_default=text("'m'"),
    )

    description: Mapped[str | None] = mapped_column(Text)

    __table_args__ = (
        CheckConstraint(
            "height_type IN ('GROSS_HEIGHT', 'NET_HEIGHT', 'OTHER')",
            name="ck_level_heights_type",
        ),
        CheckConstraint(
            "value > 0",
            name="ck_level_heights_positive_value",
        ),
        CheckConstraint(
            "length(trim(unit)) > 0",
            name="ck_level_heights_unit_not_empty",
        ),
        Index("ix_level_heights_level_id", "level_id"),
    )

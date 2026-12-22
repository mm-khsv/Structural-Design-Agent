import uuid
from datetime import date, datetime

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    String,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.types import Uuid

from app.db.base import Base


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


class ProjectType(TimestampMixin, Base):
    __tablename__ = "project_types"

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    code: Mapped[str] = mapped_column(String(50), nullable=False, unique=True)
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default=text("true")
    )


class Project(TimestampMixin, Base):
    __tablename__ = "projects"

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    project_code: Mapped[str] = mapped_column(
        String(30), nullable=False, unique=True
    )
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    project_type_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("project_types.id", ondelete="RESTRICT"),
        nullable=False,
    )
    description: Mapped[str | None] = mapped_column(Text)

    project_status: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
        default="PLANNED",
        server_default=text("'PLANNED'"),
    )
    record_status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="DRAFT",
        server_default=text("'DRAFT'"),
    )

    start_date: Mapped[date | None] = mapped_column(Date)
    expected_end_date: Mapped[date | None] = mapped_column(Date)
    actual_end_date: Mapped[date | None] = mapped_column(Date)

    __table_args__ = (
        CheckConstraint(
            "project_status IN "
            "('PLANNED', 'ACTIVE', 'ON_HOLD', 'COMPLETED', 'CANCELLED')",
            name="ck_projects_project_status",
        ),
        CheckConstraint(
            "record_status IN ('DRAFT', 'ACTIVE', 'ARCHIVED')",
            name="ck_projects_record_status",
        ),
        CheckConstraint(
            "start_date IS NULL OR expected_end_date IS NULL "
            "OR expected_end_date >= start_date",
            name="ck_projects_expected_dates",
        ),
        CheckConstraint(
            "start_date IS NULL OR actual_end_date IS NULL "
            "OR actual_end_date >= start_date",
            name="ck_projects_actual_dates",
        ),
        Index("ix_projects_name", "name"),
        Index("ix_projects_project_status", "project_status"),
        Index("ix_projects_record_status", "record_status"),
        Index("ix_projects_project_type_id", "project_type_id"),
    )


class ProjectParty(TimestampMixin, Base):
    __tablename__ = "project_parties"

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    project_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("projects.id", ondelete="RESTRICT"),
        nullable=False,
    )
    party_type: Mapped[str] = mapped_column(String(20), nullable=False)
    name: Mapped[str] = mapped_column(String(200), nullable=False)

    __table_args__ = (
        CheckConstraint(
            "party_type IN ('PERSON', 'ORGANIZATION')",
            name="ck_project_parties_party_type",
        ),
        UniqueConstraint(
            "project_id", "id", name="uq_project_parties_project_id_id"
        ),
        Index("ix_project_parties_project_id", "project_id"),
        Index("ix_project_parties_name", "name"),
    )


class ProjectPartyRole(TimestampMixin, Base):
    __tablename__ = "project_party_roles"

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    project_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("projects.id", ondelete="RESTRICT"),
        nullable=False,
    )
    project_party_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), nullable=False
    )
    role_code: Mapped[str] = mapped_column(String(50), nullable=False)
    is_primary: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=text("false")
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["project_id", "project_party_id"],
            ["project_parties.project_id", "project_parties.id"],
            name="fk_party_roles_project_party",
            ondelete="CASCADE",
        ),
        UniqueConstraint(
            "project_id",
            "project_party_id",
            "role_code",
            name="uq_project_party_role",
        ),
        Index(
            "uq_project_party_primary_role",
            "project_id",
            "role_code",
            unique=True,
            postgresql_where=text("is_primary = true"),
        ),
        Index("ix_project_party_roles_project_id", "project_id"),
    )


class ProjectContact(TimestampMixin, Base):
    __tablename__ = "project_contacts"

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    project_party_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("project_parties.id", ondelete="CASCADE"),
        nullable=False,
    )
    full_name: Mapped[str] = mapped_column(String(200), nullable=False)
    job_title: Mapped[str | None] = mapped_column(String(150))
    phone: Mapped[str | None] = mapped_column(String(30))
    email: Mapped[str | None] = mapped_column(String(254))
    is_primary: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=text("false")
    )

    __table_args__ = (
        Index("ix_project_contacts_party_id", "project_party_id"),
        Index(
            "uq_project_contact_primary",
            "project_party_id",
            unique=True,
            postgresql_where=text("is_primary = true"),
        ),
    )


class ProjectIdentifier(TimestampMixin, Base):
    __tablename__ = "project_identifiers"

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    project_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("projects.id", ondelete="RESTRICT"),
        nullable=False,
    )
    identifier_type: Mapped[str] = mapped_column(String(50), nullable=False)
    identifier_value: Mapped[str] = mapped_column(String(150), nullable=False)
    issuing_authority: Mapped[str | None] = mapped_column(String(150))

    __table_args__ = (
        CheckConstraint(
            "issuing_authority IS NULL OR length(trim(issuing_authority)) > 0",
            name="ck_project_identifier_authority_not_empty",
        ),
        Index(
            "uq_project_identifier_scope",
            "project_id",
            "identifier_type",
            text("COALESCE(issuing_authority, '')"),
            "identifier_value",
            unique=True,
        ),
        Index("ix_project_identifiers_project_id", "project_id"),
    )

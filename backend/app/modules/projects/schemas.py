from datetime import date, datetime
from typing import Literal
from uuid import UUID

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
    model_validator,
)


class ProjectTypeBase(BaseModel):
    code: str = Field(min_length=1, max_length=50)
    name: str = Field(min_length=1, max_length=150)
    description: str | None = None

    @field_validator("code", "name")
    @classmethod
    def normalize_required_strings(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("This field cannot be empty.")
        return value

    @field_validator("description")
    @classmethod
    def normalize_description(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip()
        return value or None


class ProjectTypeCreate(ProjectTypeBase):
    pass


class ProjectTypeUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=150)
    description: str | None = None
    is_active: bool | None = None

    @field_validator("name")
    @classmethod
    def normalize_name(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip()
        if not value:
            raise ValueError("Name cannot be empty.")
        return value

    @field_validator("description")
    @classmethod
    def normalize_description(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip()
        return value or None


class ProjectTypeRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    code: str
    name: str
    description: str | None
    is_active: bool
    created_at: datetime
    updated_at: datetime


class ProjectCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    project_type_id: UUID
    description: str | None = None
    start_date: date | None = None
    expected_end_date: date | None = None

    @field_validator("name")
    @classmethod
    def normalize_name(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Project name cannot be empty.")
        return value

    @field_validator("description")
    @classmethod
    def normalize_description(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip()
        return value or None

    @model_validator(mode="after")
    def validate_dates(self):
        if (
            self.start_date is not None
            and self.expected_end_date is not None
            and self.expected_end_date < self.start_date
        ):
            raise ValueError(
                "Expected end date cannot be earlier than start date."
            )
        return self


class ProjectUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    project_type_id: UUID | None = None
    description: str | None = None
    start_date: date | None = None
    expected_end_date: date | None = None
    project_status: Literal["PLANNED", "ACTIVE", "ON_HOLD", "COMPLETED", "CANCELLED"] | None = None

    @field_validator("name")
    @classmethod
    def normalize_name(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip()
        if not value:
            raise ValueError("Project name cannot be empty.")
        return value

    @field_validator("description")
    @classmethod
    def normalize_description(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip()
        return value or None

    @model_validator(mode="after")
    def validate_dates(self):
        if (
            self.start_date is not None
            and self.expected_end_date is not None
            and self.expected_end_date < self.start_date
        ):
            raise ValueError(
                "Expected end date cannot be earlier than start date."
            )
        return self


class ProjectRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    project_code: str
    name: str
    project_type_id: UUID
    description: str | None
    project_status: str
    record_status: str
    start_date: date | None
    expected_end_date: date | None
    actual_end_date: date | None
    created_at: datetime
    updated_at: datetime

# PDM02_EXTENSIONS
# -------------------------
# Project Party Schemas
# -------------------------

class ProjectPartyCreate(BaseModel):
    party_type: str
    name: str = Field(min_length=1, max_length=200)

    @field_validator("party_type")
    @classmethod
    def validate_party_type(cls, value: str) -> str:
        value = value.strip().upper()
        if value not in {"PERSON", "ORGANIZATION"}:
            raise ValueError("party_type must be PERSON or ORGANIZATION.")
        return value

    @field_validator("name")
    @classmethod
    def normalize_party_name(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Party name cannot be empty.")
        return value


class ProjectPartyUpdate(BaseModel):
    party_type: str | None = None
    name: str | None = Field(default=None, min_length=1, max_length=200)

    @field_validator("party_type")
    @classmethod
    def validate_optional_party_type(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip().upper()
        if value not in {"PERSON", "ORGANIZATION"}:
            raise ValueError("party_type must be PERSON or ORGANIZATION.")
        return value

    @field_validator("name")
    @classmethod
    def normalize_optional_party_name(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip()
        if not value:
            raise ValueError("Party name cannot be empty.")
        return value


class ProjectPartyRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    project_id: UUID
    party_type: str
    name: str
    created_at: datetime
    updated_at: datetime


# -------------------------
# Project Party Role Schemas
# -------------------------

class ProjectPartyRoleCreate(BaseModel):
    role_code: str = Field(min_length=1, max_length=50)
    is_primary: bool = False

    @field_validator("role_code")
    @classmethod
    def normalize_role_code(cls, value: str) -> str:
        value = value.strip().upper()
        if not value:
            raise ValueError("role_code cannot be empty.")
        return value


class ProjectPartyRoleRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    project_id: UUID
    project_party_id: UUID
    role_code: str
    is_primary: bool
    created_at: datetime
    updated_at: datetime


# -------------------------
# Project Contact Schemas
# -------------------------

class ProjectContactCreate(BaseModel):
    full_name: str = Field(min_length=1, max_length=200)
    job_title: str | None = Field(default=None, max_length=150)
    phone: str | None = Field(default=None, max_length=30)
    email: str | None = Field(default=None, max_length=254)
    is_primary: bool = False

    @field_validator("full_name")
    @classmethod
    def normalize_contact_name(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Contact name cannot be empty.")
        return value

    @field_validator("job_title", "phone", "email")
    @classmethod
    def normalize_contact_fields(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return value.strip() or None


class ProjectContactUpdate(BaseModel):
    full_name: str | None = Field(default=None, min_length=1, max_length=200)
    job_title: str | None = Field(default=None, max_length=150)
    phone: str | None = Field(default=None, max_length=30)
    email: str | None = Field(default=None, max_length=254)
    is_primary: bool | None = None

    @field_validator("full_name")
    @classmethod
    def normalize_optional_contact_name(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip()
        if not value:
            raise ValueError("Contact name cannot be empty.")
        return value

    @field_validator("job_title", "phone", "email")
    @classmethod
    def normalize_optional_contact_fields(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return value.strip() or None


class ProjectContactRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    project_party_id: UUID
    full_name: str
    job_title: str | None
    phone: str | None
    email: str | None
    is_primary: bool
    created_at: datetime
    updated_at: datetime


# -------------------------
# Project Identifier Schemas
# -------------------------

class ProjectIdentifierCreate(BaseModel):
    identifier_type: str = Field(min_length=1, max_length=50)
    identifier_value: str = Field(min_length=1, max_length=150)
    issuing_authority: str | None = Field(default=None, max_length=150)

    @field_validator("identifier_type", "identifier_value")
    @classmethod
    def normalize_identifier_required(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Identifier fields cannot be empty.")
        return value

    @field_validator("issuing_authority")
    @classmethod
    def normalize_authority(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return value.strip() or None


class ProjectIdentifierRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    project_id: UUID
    identifier_type: str
    identifier_value: str
    issuing_authority: str | None
    created_at: datetime
    updated_at: datetime

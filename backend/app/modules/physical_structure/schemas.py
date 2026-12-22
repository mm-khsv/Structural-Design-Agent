from datetime import datetime
from decimal import Decimal
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

# ============================================================
# Shared Schema Configuration
# ============================================================


class PhysicalStructureSchema(BaseModel):
    model_config = ConfigDict(extra="forbid")


# ============================================================
# Site Create
# ============================================================


class SiteCreate(PhysicalStructureSchema):
    name: str = Field(min_length=1, max_length=200)
    code: str | None = Field(default=None, max_length=50)
    description: str | None = None

    @field_validator("name")
    @classmethod
    def normalize_name(cls, value: str) -> str:
        value = value.strip()

        if not value:
            raise ValueError("Site name cannot be empty.")

        return value

    @field_validator("code")
    @classmethod
    def normalize_code(cls, value: str | None) -> str | None:
        if value is None:
            return None

        value = value.strip()
        return value or None

    @field_validator("description")
    @classmethod
    def normalize_description(cls, value: str | None) -> str | None:
        if value is None:
            return None

        value = value.strip()
        return value or None


# ============================================================
# Site Update
# ============================================================


class SiteUpdate(PhysicalStructureSchema):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    code: str | None = Field(default=None, max_length=50)
    description: str | None = None

    @field_validator("name", mode="before")
    @classmethod
    def normalize_name(cls, value: str | None) -> str | None:
        if value is None:
            raise ValueError("Site name cannot be null.")

        if isinstance(value, str):
            value = value.strip()

            if not value:
                raise ValueError("Site name cannot be empty.")

        return value

    @field_validator("code")
    @classmethod
    def normalize_code(cls, value: str | None) -> str | None:
        if value is None:
            return None

        value = value.strip()
        return value or None

    @field_validator("description")
    @classmethod
    def normalize_description(cls, value: str | None) -> str | None:
        if value is None:
            return None

        value = value.strip()
        return value or None


# ============================================================
# Site Read
# ============================================================


class SiteRead(PhysicalStructureSchema):
    model_config = ConfigDict(
        from_attributes=True,
        extra="forbid",
    )

    id: UUID
    project_id: UUID
    code: str | None
    name: str
    description: str | None
    lifecycle_status: Literal["ACTIVE", "INACTIVE", "RETIRED"]
    created_at: datetime
    updated_at: datetime


# ============================================================
# Site Lifecycle Status Update
# ============================================================


class SiteLifecycleStatusUpdate(PhysicalStructureSchema):
    lifecycle_status: Literal["ACTIVE", "INACTIVE", "RETIRED"]

    @field_validator("lifecycle_status", mode="before")
    @classmethod
    def normalize_lifecycle_status(cls, value: str) -> str:
        if isinstance(value, str):
            return value.strip().upper()

        return value


# ============================================================
# Building Create
# ============================================================


class BuildingCreate(PhysicalStructureSchema):
    name: str = Field(min_length=1, max_length=200)
    node_type: Literal["BUILDING", "SECTION"] = "BUILDING"
    code: str | None = Field(default=None, max_length=50)
    site_id: UUID | None = None
    parent_building_id: UUID | None = None
    description: str | None = None

    @field_validator("name")
    @classmethod
    def normalize_name(cls, value: str) -> str:
        value = value.strip()

        if not value:
            raise ValueError("Building name cannot be empty.")

        return value

    @field_validator("node_type", mode="before")
    @classmethod
    def normalize_node_type(cls, value: str) -> str:
        if isinstance(value, str):
            return value.strip().upper()

        return value

    @field_validator("code", "description")
    @classmethod
    def normalize_optional_strings(
        cls,
        value: str | None,
    ) -> str | None:
        if value is None:
            return None

        value = value.strip()
        return value or None


# ============================================================
# Building Update
# ============================================================


class BuildingUpdate(PhysicalStructureSchema):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    code: str | None = Field(default=None, max_length=50)
    site_id: UUID | None = None
    parent_building_id: UUID | None = None
    description: str | None = None

    @field_validator("name", mode="before")
    @classmethod
    def normalize_name(cls, value: str | None) -> str | None:
        if value is None:
            raise ValueError("Building name cannot be null.")

        if isinstance(value, str):
            value = value.strip()

            if not value:
                raise ValueError("Building name cannot be empty.")

        return value

    @field_validator("code", "description")
    @classmethod
    def normalize_optional_strings(
        cls,
        value: str | None,
    ) -> str | None:
        if value is None:
            return None

        value = value.strip()
        return value or None


# ============================================================
# Building Read
# ============================================================


class BuildingRead(PhysicalStructureSchema):
    model_config = ConfigDict(
        from_attributes=True,
        extra="forbid",
    )

    id: UUID
    project_id: UUID
    site_id: UUID | None
    parent_building_id: UUID | None
    code: str | None
    name: str
    node_type: Literal["BUILDING", "SECTION"]
    description: str | None
    lifecycle_status: Literal["ACTIVE", "INACTIVE", "RETIRED"]
    created_at: datetime
    updated_at: datetime


# ============================================================
# Building Lifecycle Status Update
# ============================================================


class BuildingLifecycleStatusUpdate(PhysicalStructureSchema):
    lifecycle_status: Literal["ACTIVE", "INACTIVE", "RETIRED"]

    @field_validator("lifecycle_status", mode="before")
    @classmethod
    def normalize_lifecycle_status(cls, value: str) -> str:
        if isinstance(value, str):
            return value.strip().upper()

        return value


# ============================================================
# Level Create
# ============================================================


class LevelCreate(PhysicalStructureSchema):
    name: str = Field(min_length=1, max_length=200)
    code: str | None = Field(default=None, max_length=50)
    level_type: Literal["BASEMENT", "GROUND", "FLOOR", "ROOF", "MEZZANINE", "OTHER"] = (
        "OTHER"
    )
    composition_type: Literal["ELEMENT", "PARTIAL", "COMPLEX"] = "ELEMENT"
    parent_level_id: UUID | None = None
    sort_order: int = 0
    description: str | None = None

    @field_validator("name")
    @classmethod
    def normalize_name(cls, value: str) -> str:
        value = value.strip()

        if not value:
            raise ValueError("Level name cannot be empty.")

        return value

    @field_validator("level_type", "composition_type", mode="before")
    @classmethod
    def normalize_types(cls, value: str) -> str:
        if isinstance(value, str):
            return value.strip().upper()

        return value

    @field_validator("code", "description")
    @classmethod
    def normalize_optional_strings(
        cls,
        value: str | None,
    ) -> str | None:
        if value is None:
            return None

        value = value.strip()
        return value or None


# ============================================================
# Level Update
# ============================================================


class LevelUpdate(PhysicalStructureSchema):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    code: str | None = Field(default=None, max_length=50)
    level_type: (
        Literal["BASEMENT", "GROUND", "FLOOR", "ROOF", "MEZZANINE", "OTHER"] | None
    ) = None
    composition_type: Literal["ELEMENT", "PARTIAL", "COMPLEX"] | None = None
    parent_level_id: UUID | None = None
    sort_order: int | None = None
    description: str | None = None

    @field_validator("name", mode="before")
    @classmethod
    def normalize_name(cls, value: str | None) -> str | None:
        if value is None:
            raise ValueError("Level name cannot be null.")

        if isinstance(value, str):
            value = value.strip()

            if not value:
                raise ValueError("Level name cannot be empty.")

        return value

    @field_validator(
        "level_type",
        "composition_type",
        mode="before",
    )
    @classmethod
    def normalize_types(cls, value: str | None) -> str | None:
        if value is None:
            raise ValueError("Level types cannot be null.")

        if isinstance(value, str):
            return value.strip().upper()

        return value

    @field_validator("code", "description")
    @classmethod
    def normalize_optional_strings(
        cls,
        value: str | None,
    ) -> str | None:
        if value is None:
            return None

        value = value.strip()
        return value or None


# ============================================================
# Level Read
# ============================================================


class LevelRead(PhysicalStructureSchema):
    model_config = ConfigDict(
        from_attributes=True,
        extra="forbid",
    )

    id: UUID
    building_id: UUID
    parent_level_id: UUID | None
    code: str | None
    name: str
    level_type: Literal["BASEMENT", "GROUND", "FLOOR", "ROOF", "MEZZANINE", "OTHER"]
    composition_type: Literal["ELEMENT", "PARTIAL", "COMPLEX"]
    sort_order: int
    description: str | None
    lifecycle_status: Literal["ACTIVE", "INACTIVE", "RETIRED"]
    created_at: datetime
    updated_at: datetime


# ============================================================
# Level Lifecycle Status Update
# ============================================================


class LevelLifecycleStatusUpdate(PhysicalStructureSchema):
    lifecycle_status: Literal["ACTIVE", "INACTIVE", "RETIRED"]

    @field_validator("lifecycle_status", mode="before")
    @classmethod
    def normalize_lifecycle_status(cls, value: str) -> str:
        if isinstance(value, str):
            return value.strip().upper()

        return value


# ============================================================
# Vertical Datum Create
# ============================================================


class VerticalDatumCreate(PhysicalStructureSchema):
    code: str = Field(min_length=1, max_length=50)
    name: str = Field(min_length=1, max_length=200)
    datum_type: Literal[
        "PROJECT_LOCAL",
        "SURVEY_REFERENCE",
        "NATIONAL_REFERENCE",
        "OTHER",
    ] = "PROJECT_LOCAL"
    external_reference: str | None = Field(default=None, max_length=200)
    description: str | None = None

    @field_validator("code", "name", mode="before")
    @classmethod
    def normalize_required_strings(cls, value: str) -> str:
        if not isinstance(value, str):
            return value

        value = value.strip()

        if not value:
            raise ValueError("Value cannot be empty.")

        return value

    @field_validator("datum_type", mode="before")
    @classmethod
    def normalize_datum_type(cls, value: str) -> str:
        if isinstance(value, str):
            return value.strip().upper()

        return value

    @field_validator("external_reference", "description")
    @classmethod
    def normalize_optional_strings(
        cls,
        value: str | None,
    ) -> str | None:
        if value is None:
            return None

        value = value.strip()
        return value or None


# ============================================================
# Vertical Datum Update
# ============================================================


class VerticalDatumUpdate(PhysicalStructureSchema):
    code: str | None = Field(default=None, min_length=1, max_length=50)
    name: str | None = Field(default=None, min_length=1, max_length=200)
    datum_type: (
        Literal[
            "PROJECT_LOCAL",
            "SURVEY_REFERENCE",
            "NATIONAL_REFERENCE",
            "OTHER",
        ]
        | None
    ) = None
    external_reference: str | None = Field(default=None, max_length=200)
    description: str | None = None

    @field_validator("code", "name", mode="before")
    @classmethod
    def normalize_required_strings(cls, value: str | None) -> str | None:
        if value is None:
            raise ValueError("Code and name cannot be null.")

        if isinstance(value, str):
            value = value.strip()

            if not value:
                raise ValueError("Value cannot be empty.")

        return value

    @field_validator("datum_type", mode="before")
    @classmethod
    def normalize_datum_type(cls, value: str | None) -> str | None:
        if value is None:
            raise ValueError("Datum type cannot be null.")

        if isinstance(value, str):
            return value.strip().upper()

        return value

    @field_validator("external_reference", "description")
    @classmethod
    def normalize_optional_strings(
        cls,
        value: str | None,
    ) -> str | None:
        if value is None:
            return None

        value = value.strip()
        return value or None


# ============================================================
# Vertical Datum Read
# ============================================================


class VerticalDatumRead(PhysicalStructureSchema):
    model_config = ConfigDict(
        from_attributes=True,
        extra="forbid",
    )

    id: UUID
    project_id: UUID
    code: str
    name: str
    datum_type: Literal[
        "PROJECT_LOCAL",
        "SURVEY_REFERENCE",
        "NATIONAL_REFERENCE",
        "OTHER",
    ]
    external_reference: str | None
    description: str | None
    created_at: datetime
    updated_at: datetime


# ============================================================
# Level Elevation Create
# ============================================================


class LevelElevationCreate(PhysicalStructureSchema):
    elevation_type: Literal["SSL", "FFL", "OTHER"]
    reference_type: Literal["RELATIVE", "ABSOLUTE"]
    value: Decimal
    unit: str = Field(default="m", min_length=1, max_length=10)
    vertical_datum_id: UUID | None = None
    context_code: str | None = Field(default=None, max_length=50)
    description: str | None = None

    @field_validator("elevation_type", "reference_type", mode="before")
    @classmethod
    def normalize_elevation_enums(cls, value):
        return value.strip().upper() if isinstance(value, str) else value

    @field_validator("unit")
    @classmethod
    def normalize_unit(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Unit cannot be empty.")
        return value

    @field_validator("context_code", "description")
    @classmethod
    def normalize_optional_text(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip()
        return value or None


# ============================================================
# Level Elevation Update
# ============================================================


class LevelElevationUpdate(PhysicalStructureSchema):
    elevation_type: Literal["SSL", "FFL", "OTHER"] | None = None
    reference_type: Literal["RELATIVE", "ABSOLUTE"] | None = None
    value: Decimal | None = None
    unit: str | None = Field(default=None, min_length=1, max_length=10)
    vertical_datum_id: UUID | None = None
    context_code: str | None = Field(default=None, max_length=50)
    description: str | None = None

    @field_validator("elevation_type", "reference_type", mode="before")
    @classmethod
    def normalize_update_enums(cls, value):
        if value is None:
            raise ValueError("Elevation enum fields cannot be null.")
        return value.strip().upper() if isinstance(value, str) else value

    @field_validator("value")
    @classmethod
    def validate_value(cls, value: Decimal | None) -> Decimal:
        if value is None:
            raise ValueError("Elevation value cannot be null.")
        return value

    @field_validator("unit")
    @classmethod
    def normalize_update_unit(cls, value: str | None) -> str:
        if value is None:
            raise ValueError("Unit cannot be null.")
        value = value.strip()
        if not value:
            raise ValueError("Unit cannot be empty.")
        return value

    @field_validator("context_code", "description")
    @classmethod
    def normalize_update_optional_text(
        cls,
        value: str | None,
    ) -> str | None:
        if value is None:
            return None
        value = value.strip()
        return value or None


# ============================================================
# Level Elevation Read
# ============================================================


class LevelElevationRead(PhysicalStructureSchema):
    model_config = ConfigDict(from_attributes=True, extra="forbid")

    id: UUID
    level_id: UUID
    vertical_datum_id: UUID | None
    elevation_type: Literal["SSL", "FFL", "OTHER"]
    reference_type: Literal["RELATIVE", "ABSOLUTE"]
    value: Decimal
    unit: str
    context_code: str | None
    description: str | None
    created_at: datetime
    updated_at: datetime


# ============================================================
# Level Height Create
# ============================================================


class LevelHeightCreate(PhysicalStructureSchema):
    height_type: Literal["GROSS_HEIGHT", "NET_HEIGHT", "OTHER"]
    value: Decimal = Field(gt=0)
    unit: str = Field(default="m", min_length=1, max_length=10)
    description: str | None = None

    @field_validator("height_type", mode="before")
    @classmethod
    def normalize_height_type(cls, value):
        return value.strip().upper() if isinstance(value, str) else value

    @field_validator("unit")
    @classmethod
    def normalize_unit(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Unit cannot be empty.")
        return value

    @field_validator("description")
    @classmethod
    def normalize_description(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip()
        return value or None


# ============================================================
# Level Height Update
# ============================================================


class LevelHeightUpdate(PhysicalStructureSchema):
    height_type: Literal["GROSS_HEIGHT", "NET_HEIGHT", "OTHER"] | None = None
    value: Decimal | None = None
    unit: str | None = Field(default=None, min_length=1, max_length=10)
    description: str | None = None

    @field_validator("height_type", mode="before")
    @classmethod
    def normalize_update_height_type(cls, value):
        if value is None:
            raise ValueError("Height type cannot be null.")
        return value.strip().upper() if isinstance(value, str) else value

    @field_validator("value")
    @classmethod
    def validate_update_value(cls, value: Decimal | None) -> Decimal:
        if value is None:
            raise ValueError("Height value cannot be null.")
        if value <= 0:
            raise ValueError("Height value must be positive.")
        return value

    @field_validator("unit", mode="before")
    @classmethod
    def normalize_update_unit(cls, value):
        if value is None:
            raise ValueError("Unit cannot be null.")
        if isinstance(value, str):
            value = value.strip()
            if not value:
                raise ValueError("Unit cannot be empty.")
        return value

    @field_validator("description")
    @classmethod
    def normalize_update_description(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip()
        return value or None


# ============================================================
# Level Height Read
# ============================================================


class LevelHeightRead(PhysicalStructureSchema):
    model_config = ConfigDict(from_attributes=True, extra="forbid")

    id: UUID
    level_id: UUID
    height_type: Literal["GROSS_HEIGHT", "NET_HEIGHT", "OTHER"]
    value: Decimal
    unit: str
    description: str | None
    created_at: datetime
    updated_at: datetime

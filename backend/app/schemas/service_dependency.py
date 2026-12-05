
from datetime import datetime
from uuid import UUID

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
    model_validator,
)


class ServiceDependencyCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    environment_id: UUID
    source_service_id: UUID
    target_service_id: UUID

    dependency_type: str = Field(
        default="calls",
        min_length=1,
        max_length=50,
    )

    @field_validator("dependency_type")
    @classmethod
    def normalize_dependency_type(cls, value: str) -> str:
        value = value.strip()

        if not value:
            raise ValueError("dependency_type cannot be empty")

        return value

    @model_validator(mode="after")
    def validate_service_relationship(self):
        if self.source_service_id == self.target_service_id:
            raise ValueError(
                "A service cannot depend on itself"
            )

        return self


class ServiceDependencyResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    organization_id: UUID
    environment_id: UUID

    source_service_id: UUID
    target_service_id: UUID

    dependency_type: str

    discovered_at: datetime
    created_at: datetime
    updated_at: datetime


class ServiceDependencyListResponse(BaseModel):
    total: int
    limit: int
    offset: int

    items: list[ServiceDependencyResponse]

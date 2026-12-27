from uuid import UUID

from pydantic import BaseModel, ConfigDict


class ServiceResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    organization_id: UUID
    environment_id: UUID
    name: str
    slug: str
    description: str | None
    service_type: str | None


class ServiceListResponse(BaseModel):
    total: int
    limit: int
    offset: int
    items: list[ServiceResponse]
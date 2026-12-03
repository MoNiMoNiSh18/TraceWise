
from datetime import datetime, timezone

from fastapi import Depends, HTTPException, Security
from fastapi.security import APIKeyHeader
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.models.identity import Organization
from app.models.resources import APIKey
from app.services.api_keys import verify_api_key


api_key_header = APIKeyHeader(
    name="X-API-Key",
    auto_error=False,
)


def get_current_api_key(
    raw_api_key: str | None = Security(api_key_header),
    db: Session = Depends(get_db),
) -> APIKey:
    if not raw_api_key or not raw_api_key.startswith("tw_live_"):
        raise HTTPException(
            status_code=401,
            detail="Invalid or missing API key",
        )

    key_prefix = raw_api_key[:16]

    candidate_keys = db.scalars(
        select(APIKey).where(APIKey.key_prefix == key_prefix)
    ).all()

    api_key = next(
        (
            candidate
            for candidate in candidate_keys
            if verify_api_key(raw_api_key, candidate.key_hash)
        ),
        None,
    )

    if api_key is None:
        raise HTTPException(
            status_code=401,
            detail="Invalid or missing API key",
        )

    now = datetime.now(timezone.utc)

    if api_key.revoked_at is not None:
        raise HTTPException(
            status_code=401,
            detail="Invalid or revoked API key",
        )

    if api_key.expires_at is not None and api_key.expires_at <= now:
        raise HTTPException(
            status_code=401,
            detail="API key has expired",
        )

    organization = db.get(Organization, api_key.organization_id)

    if organization is None or not organization.is_active:
        raise HTTPException(
            status_code=403,
            detail="Organization is inactive",
        )

    api_key.last_used_at = now

    return api_key


def require_scope(required_scope: str):
    def scope_checker(
        api_key: APIKey = Depends(get_current_api_key),
    ) -> APIKey:
        if required_scope not in (api_key.scopes or []):
            raise HTTPException(
                status_code=403,
                detail=f"API key requires scope: {required_scope}",
            )

        return api_key

    return scope_checker

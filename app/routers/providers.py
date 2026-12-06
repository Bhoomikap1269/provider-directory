from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db import get_session
from app.errors import ApiError
from app.models import Location, Provider
from app.schemas import ErrorResponse, ProviderCreate, ProviderOut, ProviderPage, ProviderUpdate, State, Zip
from app.security import require_scope

router = APIRouter(prefix="/v1/providers", tags=["providers"])

ERRORS = {
    401: {"model": ErrorResponse, "description": "Missing or invalid API key"},
    403: {"model": ErrorResponse, "description": "API key lacks the required scope"},
    422: {"model": ErrorResponse, "description": "Validation failed"},
}

DbSession = Annotated[Session, Depends(get_session)]


def _get_or_404(session: Session, npi: str) -> Provider:
    provider = session.scalar(select(Provider).where(Provider.npi == npi))
    if provider is None:
        raise ApiError(404, "provider_not_found", f"No provider with NPI {npi}")
    return provider


@router.get(
    "",
    response_model=ProviderPage,
    responses=ERRORS,
    dependencies=[Depends(require_scope("read"))],
    summary="Search providers",
)
def search_providers(
    session: DbSession,
    specialty: Annotated[str | None, Query(max_length=100, description="Case-insensitive exact match")] = None,
    name: Annotated[str | None, Query(min_length=2, max_length=100, description="Prefix of last name")] = None,
    state: Annotated[State | None, Query(description="Two-letter code; matches any location")] = None,
    zip: Annotated[Zip | None, Query(description="Matches on the first five digits")] = None,
    accepting_new_patients: bool | None = None,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
) -> ProviderPage:
    stmt = select(Provider)
    if specialty:
        stmt = stmt.where(func.lower(Provider.specialty) == specialty.strip().lower())
    if name:
        # Escape LIKE wildcards so a partner searching "O_Brien" doesn't get a wildcard match.
        prefix = name.strip().lower().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        stmt = stmt.where(func.lower(Provider.last_name).like(prefix + "%", escape="\\"))
    if accepting_new_patients is not None:
        stmt = stmt.where(Provider.accepting_new_patients.is_(accepting_new_patients))
    if state or zip:
        loc = select(Location.provider_id)
        if state:
            loc = loc.where(Location.state == state)
        if zip:
            loc = loc.where(func.left(Location.zip, 5) == zip[:5])
        stmt = stmt.where(Provider.id.in_(loc))

    total = session.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    rows = session.scalars(
        stmt.order_by(Provider.last_name, Provider.first_name, Provider.npi)
        .limit(page_size)
        .offset((page - 1) * page_size)
    ).all()
    return ProviderPage(
        items=[ProviderOut.model_validate(p) for p in rows], total=total, page=page, page_size=page_size
    )


@router.get(
    "/{npi}",
    response_model=ProviderOut,
    responses={**ERRORS, 404: {"model": ErrorResponse, "description": "No provider with that NPI"}},
    dependencies=[Depends(require_scope("read"))],
    summary="Get one provider by NPI",
)
def get_provider(npi: str, session: DbSession) -> Provider:
    return _get_or_404(session, npi)


@router.post(
    "",
    status_code=201,
    response_model=ProviderOut,
    responses={**ERRORS, 409: {"model": ErrorResponse, "description": "A provider with this NPI exists"}},
    dependencies=[Depends(require_scope("write"))],
    summary="Create a provider",
)
def create_provider(body: ProviderCreate, session: DbSession, response: Response) -> Provider:
    data = body.model_dump(exclude={"locations"})
    provider = Provider(**data, locations=[Location(**loc.model_dump()) for loc in body.locations])
    session.add(provider)
    try:
        session.commit()
    except IntegrityError as exc:
        # The unique index is the source of truth, so two concurrent creates can't both win.
        session.rollback()
        raise ApiError(409, "duplicate_npi", f"A provider with NPI {body.npi} already exists") from exc
    session.refresh(provider)
    response.headers["Location"] = f"/v1/providers/{provider.npi}"
    return provider


@router.patch(
    "/{npi}",
    response_model=ProviderOut,
    responses={**ERRORS, 404: {"model": ErrorResponse, "description": "No provider with that NPI"}},
    dependencies=[Depends(require_scope("write"))],
    summary="Update a provider (partial)",
)
def update_provider(npi: str, body: ProviderUpdate, session: DbSession) -> Provider:
    provider = _get_or_404(session, npi)
    changes = body.model_dump(exclude_unset=True, exclude={"locations"})
    for field, value in changes.items():
        setattr(provider, field, value)
    if body.locations is not None:
        provider.locations = [Location(**loc.model_dump()) for loc in body.locations]
    session.commit()
    session.refresh(provider)
    return provider


@router.delete(
    "/{npi}",
    status_code=204,
    responses={**ERRORS, 404: {"model": ErrorResponse, "description": "No provider with that NPI"}},
    dependencies=[Depends(require_scope("write"))],
    summary="Delete a provider and its locations",
)
def delete_provider(npi: str, session: DbSession) -> Response:
    session.delete(_get_or_404(session, npi))
    session.commit()
    return Response(status_code=204)

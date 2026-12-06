from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db import get_session
from app.models import Location, Provider
from app.routers.providers import ERRORS
from app.schemas import SpecialtyCount, SpecialtyList, State
from app.security import require_scope

router = APIRouter(prefix="/v1/specialties", tags=["specialties"])


@router.get(
    "",
    response_model=SpecialtyList,
    responses=ERRORS,
    dependencies=[Depends(require_scope("read"))],
    summary="List specialties with provider counts",
)
def list_specialties(
    session: Annotated[Session, Depends(get_session)],
    state: Annotated[State | None, Query(description="Only count providers with a location in this state")] = None,
) -> SpecialtyList:
    """Lets partners build a specialty picker from real data instead of hardcoding a list.

    Specialties that differ only by case ("Cardiology", "cardiology") are counted together, the same way
    the `specialty` search filter matches them.
    """
    key = func.lower(Provider.specialty)
    # COLLATE "C" makes the display name deterministic across database locales: uppercase sorts first,
    # so "Cardiology" wins over "cardiology".
    display = func.min(Provider.specialty.collate("C"))
    count = func.count(Provider.id)
    stmt = select(display, count).group_by(key).order_by(count.desc(), key)
    if state:
        stmt = stmt.where(Provider.id.in_(select(Location.provider_id).where(Location.state == state)))
    rows = session.execute(stmt).all()
    return SpecialtyList(items=[SpecialtyCount(specialty=name, providers=n) for name, n in rows])

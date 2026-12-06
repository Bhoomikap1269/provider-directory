"""Request and response models. Everything a partner sends is validated here before it reaches the database."""

from datetime import datetime
from typing import Annotated

from pydantic import AfterValidator, BaseModel, ConfigDict, EmailStr, Field, StringConstraints, model_validator

from app.validators import is_valid_npi, normalize_phone, normalize_state, normalize_zip


def _check_npi(value: str) -> str:
    if not is_valid_npi(value):
        raise ValueError("must be a valid 10-digit NPI (starts with 1 or 2, passes the CMS check digit)")
    return value


Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
Npi = Annotated[str, StringConstraints(strip_whitespace=True), AfterValidator(_check_npi)]
State = Annotated[str, AfterValidator(normalize_state)]
Zip = Annotated[str, AfterValidator(normalize_zip)]
Phone = Annotated[str, AfterValidator(normalize_phone)]


class Strict(BaseModel):
    # Unknown fields are rejected instead of silently dropped, so partner typos surface immediately.
    model_config = ConfigDict(extra="forbid")


class LocationIn(Strict):
    address_line1: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
    address_line2: Annotated[str, StringConstraints(strip_whitespace=True, max_length=200)] | None = None
    city: Name
    state: State
    zip: Zip
    is_primary: bool = False


def _one_primary(locations: list[LocationIn] | None) -> None:
    if locations and sum(loc.is_primary for loc in locations) > 1:
        raise ValueError("at most one location can be primary")


class ProviderCreate(Strict):
    npi: Npi = Field(examples=["1234567893"])
    first_name: Name
    last_name: Name
    credential: Annotated[str, StringConstraints(strip_whitespace=True, max_length=20)] | None = Field(
        default=None, examples=["MD"]
    )
    specialty: Name = Field(examples=["Family Medicine"])
    phone: Phone | None = Field(default=None, examples=["(317) 555-0142"])
    email: EmailStr | None = None
    accepting_new_patients: bool = True
    locations: list[LocationIn] = Field(default_factory=list, max_length=20)

    @model_validator(mode="after")
    def _primary(self) -> "ProviderCreate":
        _one_primary(self.locations)
        return self


class ProviderUpdate(Strict):
    """Partial update. NPI is the identifier and can't change. If `locations` is sent, it replaces the list."""

    first_name: Name | None = None
    last_name: Name | None = None
    credential: Annotated[str, StringConstraints(strip_whitespace=True, max_length=20)] | None = None
    specialty: Name | None = None
    phone: Phone | None = None
    email: EmailStr | None = None
    accepting_new_patients: bool | None = None
    locations: list[LocationIn] | None = Field(default=None, max_length=20)

    @model_validator(mode="after")
    def _primary(self) -> "ProviderUpdate":
        _one_primary(self.locations)
        return self


class LocationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    address_line1: str
    address_line2: str | None
    city: str
    state: str
    zip: str
    is_primary: bool


class ProviderOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    npi: str
    first_name: str
    last_name: str
    credential: str | None
    specialty: str
    phone: str | None
    email: str | None
    accepting_new_patients: bool
    locations: list[LocationOut]
    created_at: datetime
    updated_at: datetime


class ProviderPage(BaseModel):
    items: list[ProviderOut]
    total: int
    page: int
    page_size: int


class SpecialtyCount(BaseModel):
    specialty: str = Field(examples=["Cardiology"])
    providers: int = Field(examples=[12])


class SpecialtyList(BaseModel):
    items: list[SpecialtyCount]


class ErrorDetail(BaseModel):
    field: str
    message: str


class ErrorBody(BaseModel):
    code: str = Field(examples=["validation_error"])
    message: str
    details: list[ErrorDetail] = []


class ErrorResponse(BaseModel):
    error: ErrorBody

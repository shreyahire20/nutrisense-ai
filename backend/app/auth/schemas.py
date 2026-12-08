"""Request/response models for the auth component."""

import uuid

from pydantic import BaseModel, EmailStr, Field, field_validator

from app.auth.preferences import GOAL_VALUES, GOALS, RESTRICTION_VALUES, RESTRICTIONS


class SignupRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    name: str | None = Field(default=None, max_length=100)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class UserOut(BaseModel):
    id: uuid.UUID
    email: str
    name: str | None
    restrictions: list[str]
    goals: list[str]
    onboarding_completed: bool

    model_config = {"from_attributes": True}


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


class PreferencesRequest(BaseModel):
    """Survey answers (FR-02). Only catalogue values are accepted: tap-only, no free text
    (NFR-09)."""

    restrictions: list[str] = []
    goals: list[str] = []

    @field_validator("restrictions")
    @classmethod
    def _known_restrictions(cls, values: list[str]) -> list[str]:
        unknown = set(values) - RESTRICTION_VALUES
        if unknown:
            raise ValueError(f"unknown restrictions: {sorted(unknown)}")
        return sorted(set(values))

    @field_validator("goals")
    @classmethod
    def _known_goals(cls, values: list[str]) -> list[str]:
        unknown = set(values) - GOAL_VALUES
        if unknown:
            raise ValueError(f"unknown goals: {sorted(unknown)}")
        return sorted(set(values))


class OptionOut(BaseModel):
    value: str
    label: str


class PreferenceOptions(BaseModel):
    restrictions: list[OptionOut] = [OptionOut(value=o.value, label=o.label) for o in RESTRICTIONS]
    goals: list[OptionOut] = [OptionOut(value=o.value, label=o.label) for o in GOALS]

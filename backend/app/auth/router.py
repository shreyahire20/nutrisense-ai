"""Auth & Onboarding component (CONTEXT.md §7): signup, login, JWT, preference survey.
FR-01, FR-02, FR-03, FR-04, NFR-06 – see specs/NUTRI-10.md."""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth.dependencies import CurrentUser, get_current_user
from app.auth.schemas import (
    LoginRequest,
    PreferenceOptions,
    PreferencesRequest,
    SignupRequest,
    TokenResponse,
    UserOut,
)
from app.auth.security import create_access_token, hash_password, verify_password
from app.config import Settings, get_settings
from app.db import get_db
from app.models import User

router = APIRouter(prefix="/api/v1/auth", tags=["auth"])

DbSession = Annotated[Session, Depends(get_db)]
AppSettings = Annotated[Settings, Depends(get_settings)]

INVALID_CREDENTIALS = "Invalid email or password"


def _token_response(user: User, settings: Settings) -> TokenResponse:
    return TokenResponse(
        access_token=create_access_token(user.id, settings), user=UserOut.model_validate(user)
    )


@router.get("/", dependencies=[Depends(get_current_user)])
def component_info() -> dict[str, str]:
    """Placeholder from WP1 (NUTRI-9 AC-7); protected like every non-public route."""
    return {"component": "auth"}


@router.post("/signup", status_code=status.HTTP_201_CREATED)
def signup(payload: SignupRequest, db: DbSession, settings: AppSettings) -> TokenResponse:
    """FR-01: create an account. Email is stored lower-case; password as a bcrypt hash."""
    email = payload.email.lower()
    if db.scalar(select(User.id).where(User.email == email)) is not None:
        raise HTTPException(
            status.HTTP_409_CONFLICT, detail="An account with this email already exists"
        )
    user = User(
        id=uuid.uuid4(),
        email=email,
        password_hash=hash_password(payload.password),
        name=payload.name,
        restrictions=[],
        goals=[],
        active=True,
        onboarding_completed=False,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return _token_response(user, settings)


@router.post("/login")
def login(payload: LoginRequest, db: DbSession, settings: AppSettings) -> TokenResponse:
    """FR-01, FR-03: verify credentials and issue a signed session token.
    Every failure returns the same message so accounts cannot be enumerated."""
    user = db.scalar(select(User).where(User.email == payload.email.lower()))
    if user is None or not user.active or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, detail=INVALID_CREDENTIALS)
    return _token_response(user, settings)


@router.get("/me")
def me(user: CurrentUser) -> UserOut:
    """FR-03: the token identifies the user."""
    return UserOut.model_validate(user)


@router.get("/preference-options", dependencies=[Depends(get_current_user)])
def preference_options() -> PreferenceOptions:
    """FR-02, NFR-09: the fixed tap-only catalogues the survey renders."""
    return PreferenceOptions()


@router.put("/preferences")
def update_preferences(payload: PreferencesRequest, user: CurrentUser, db: DbSession) -> UserOut:
    """FR-02: store restrictions and goals; completes onboarding."""
    user.restrictions = payload.restrictions
    user.goals = payload.goals
    user.onboarding_completed = True
    db.add(user)
    db.commit()
    db.refresh(user)
    return UserOut.model_validate(user)

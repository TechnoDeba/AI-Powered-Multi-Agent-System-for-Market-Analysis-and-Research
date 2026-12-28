"""Registration, login and 'who am I' endpoints."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.security import OAuth2PasswordRequestForm

from app.api.deps import CurrentUser, DbSession
from app.core.config import get_settings
from app.core.rate_limit import (
    failed_logins_per_address,
    failed_logins_per_email,
    registrations_per_address,
    stop_if_blocked,
)
from app.core.security import create_access_token
from app.schemas import Token, UserOut, UserRegister
from app.services import user_service

router = APIRouter(prefix="/auth", tags=["auth"])


def _address(request: Request) -> str:
    """Who is asking, for the limits on failed logins."""
    forwarded = request.headers.get("x-forwarded-for") if get_settings().trust_proxy else None
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


@router.post("/register", response_model=UserOut, status_code=status.HTTP_201_CREATED)
def register(data: UserRegister, db: DbSession, request: Request):
    stop_if_blocked((registrations_per_address, _address(request)))
    registrations_per_address.add(_address(request))
    try:
        return user_service.register_user(db, data)
    except user_service.EmailAlreadyRegisteredError:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail="Email is already registered"
        ) from None


@router.post("/login", response_model=Token)
def login(form: Annotated[OAuth2PasswordRequestForm, Depends()], db: DbSession, request: Request):
    """Standard OAuth2 password form: the `username` field carries the email address."""
    email, address = form.username.strip().lower(), _address(request)
    stop_if_blocked((failed_logins_per_email, email), (failed_logins_per_address, address))
    user = user_service.authenticate_user(db, form.username, form.password)
    if user is None:
        failed_logins_per_email.add(email)
        failed_logins_per_address.add(address)
        # Same message for "unknown email" and "wrong password", so attackers learn nothing.
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    failed_logins_per_email.forget(email)
    settings = get_settings()
    return Token(
        access_token=create_access_token(user.user_id),
        expires_in=settings.access_token_expire_minutes * 60,
    )


@router.get("/me", response_model=UserOut)
def read_current_user(current_user: CurrentUser):
    return current_user

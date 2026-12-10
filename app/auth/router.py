from typing import Annotated

from fastapi import APIRouter, Cookie, Depends, HTTPException, Response, status

from app.auth import service
from app.auth.dependencies import (
    SESSION_COOKIE_NAME,
    CurrentUserDependency,
    DbDependency,
)
from app.auth.errors import (
    EmailAlreadyRegisteredError,
    IncorrectPasswordError,
    InvalidCredentialsError,
)
from app.auth.schemas import (
    ChangePasswordRequest,
    SignInRequest,
    SignUpRequest,
    UserResponse,
)
from app.core.config import get_settings
from app.core.rate_limit import rate_limit

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post(
    path="/sign-up",
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(rate_limit("5/hour"))],
)
async def sign_up(db: DbDependency, body: SignUpRequest) -> UserResponse:
    try:
        user = await service.sign_up(db, body)

    except EmailAlreadyRegisteredError:
        raise HTTPException(
            status.HTTP_409_CONFLICT, "Email already registered"
        ) from None

    return UserResponse.model_validate(user)


@router.post(
    path="/sign-in",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(rate_limit("5/minute"))],
)
async def sign_in(db: DbDependency, body: SignInRequest, response: Response) -> None:
    try:
        token = await service.sign_in(db, body)
    except InvalidCredentialsError:
        raise HTTPException(
            status.HTTP_401_UNAUTHORIZED, "Invalid email or password"
        ) from None

    response.set_cookie(
        key=SESSION_COOKIE_NAME,
        value=token,
        # la cookie vence a los 7 dias. igual que la sesion en la base.
        max_age=int(service.SESSION_DURATION.total_seconds()),
        # js no puede leerlo
        # en caso de un XSS, no se pueden robar la sesion
        httponly=True,
        # True fuera de local, la cookie viaja por https
        # en local va en False porque se usa http://...
        secure=not get_settings().is_local,
        # el navegador no manda la cookie en POST que vienen de otros sitios
        # cubre la mayoria de CSRF
        samesite="lax",
    )


@router.post("/sign-out", status_code=status.HTTP_204_NO_CONTENT)
async def sign_out(
    db: DbDependency,
    response: Response,
    session_token: Annotated[str | None, Cookie(alias=SESSION_COOKIE_NAME)] = None,
) -> None:
    if session_token is not None:
        await service.sign_out(db, session_token)

    response.delete_cookie(
        key=SESSION_COOKIE_NAME,
        httponly=True,
        secure=not get_settings().is_local,
        samesite="lax",
    )


@router.get("/me")
async def get_me(user: CurrentUserDependency) -> UserResponse:
    return UserResponse.model_validate(user)


@router.post(
    path="/change-password",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(rate_limit("5/minute"))],
)
async def change_password(
    db: DbDependency,
    user: CurrentUserDependency,
    body: ChangePasswordRequest,
    session_token: Annotated[str, Cookie(alias=SESSION_COOKIE_NAME)],
) -> None:
    try:
        await service.change_password(db, user, session_token, body)
    except IncorrectPasswordError:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST, "Current password is incorrect"
        ) from None

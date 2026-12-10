from typing import Annotated

from fastapi import Cookie, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.models import User
from app.auth.service import get_user_by_session_token
from app.core.db import get_db

SESSION_COOKIE_NAME = "session"

DbDependency = Annotated[AsyncSession, Depends(get_db)]


async def get_current_user(
    db: DbDependency,
    session_token: Annotated[str | None, Cookie(alias=SESSION_COOKIE_NAME)] = None,
) -> User:
    if session_token is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Not authenticated")

    user = await get_user_by_session_token(db, session_token)
    if user is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid or expired session")

    return user


CurrentUserDependency = Annotated[User, Depends(get_current_user)]

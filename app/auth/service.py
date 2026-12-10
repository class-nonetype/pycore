import asyncio
from datetime import UTC, datetime, timedelta

from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.errors import (
    EmailAlreadyRegisteredError,
    IncorrectPasswordError,
    InvalidCredentialsError,
)
from app.auth.models import Session, User
from app.auth.schemas import ChangePasswordRequest, SignInRequest, SignUpRequest
from app.auth.security import (
    generate_session_token,
    hash_password,
    hash_session_token,
    verify_password,
)

SESSION_DURATION = timedelta(days=7)


async def sign_up(db: AsyncSession, body: SignUpRequest) -> User:
    password = await asyncio.to_thread(hash_password, body.password)

    user = User(email=body.email.lower(), password=password)
    db.add(user)

    try:
        await db.commit()

    except IntegrityError:
        await db.rollback()
        raise EmailAlreadyRegisteredError from None

    await db.refresh(user)

    return user


async def sign_in(db: AsyncSession, body: SignInRequest) -> str:
    user = await db.scalar(select(User).where(User.email == body.email.lower()))
    if user is None:
        raise InvalidCredentialsError

    is_valid, new_hash = await asyncio.to_thread(
        verify_password, body.password, user.password
    )
    if not is_valid:
        raise InvalidCredentialsError

    if new_hash is not None:
        user.password = new_hash

    token = generate_session_token()
    db.add(
        Session(
            token=hash_session_token(token),
            user_id=user.id,
            expires_at=datetime.now(UTC) + SESSION_DURATION,
        )
    )
    await db.commit()

    return token


async def sign_out(db: AsyncSession, token: str) -> None:
    await db.execute(delete(Session).where(Session.token == hash_session_token(token)))
    await db.commit()


async def get_user_by_session_token(db: AsyncSession, token: str) -> User | None:
    return await db.scalar(
        select(User)
        .join(Session, Session.user_id == User.id)
        .where(
            Session.token == hash_session_token(token),
            Session.expires_at > datetime.now(UTC),
        )
    )


async def delete_expired_sessions(db: AsyncSession) -> int:
    result = await db.scalars(
        delete(Session)
        # borra en una sola consulta todas las sesiones vencidas
        .where(Session.expires_at <= datetime.now(UTC))
        .returning(Session.id)
    )

    delete_count = len(result.all())
    await db.commit()
    return delete_count


async def change_password(
    db: AsyncSession,
    user: User,
    current_session_token: str,
    body: ChangePasswordRequest,
) -> None:
    is_valid, _ = await asyncio.to_thread(
        verify_password, body.current_password, user.password
    )
    if not is_valid:
        raise IncorrectPasswordError

    user.password = await asyncio.to_thread(hash_password, body.new_password)

    await db.execute(
        delete(Session).where(
            Session.user_id == user.id,
            Session.token != hash_session_token(current_session_token),
        )
    )
    await db.commit()

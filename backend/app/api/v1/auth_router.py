"""Authentication & investigator registration endpoints (JWT + PBKDF2)."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.security import (
    create_access_token,
    hash_password,
    require_roles,
    verify_password,
)
from app.database.session import get_db_session
from app.models.audit import AuditEvent
from app.models.identity import Role, User
from app.schemas.phase1 import LoginRequest, RegisterRequest, TokenResponse

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
async def register_user(
    payload: RegisterRequest,
    db: AsyncSession = Depends(get_db_session),
) -> TokenResponse:
    """Register an investigator account (disabled by default unless ALLOW_PUBLIC_REGISTRATION=true)."""
    settings = get_settings()
    if not settings.allow_public_registration:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Public registration is disabled. Contact an administrator.",
        )
    if settings.environment.lower() == "production" and payload.role not in ("analyst", "viewer"):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Self-assignment of privileged roles is not permitted.",
        )
    email_norm = payload.email.strip().lower()
    existing = (
        await db.execute(select(User).where(User.email == email_norm))
    ).scalars().first()
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        )

    role = (
        await db.execute(select(Role).where(Role.name == payload.role))
    ).scalars().first()
    if role is None:
        role = Role(
            name=payload.role,
            description=f"AEGIS-X {payload.role} role",
            permissions={"complaints": True, "investigations": payload.role != "viewer"},
        )
        db.add(role)
        await db.flush()

    user = User(
        email=email_norm,
        full_name=payload.full_name.strip(),
        hashed_password=hash_password(payload.password),
        role_id=role.id,
        is_active=True,
    )
    db.add(user)
    await db.flush()

    db.add(
        AuditEvent(
            actor_user_id=user.id,
            action="auth.register",
            resource_type="user",
            resource_id=str(user.id),
            outcome="success",
            details=f"Registered account with role '{role.name}'.",
        )
    )
    await db.commit()

    token = create_access_token(
        subject=str(user.id),
        role=role.name,
        extra_claims={"email": user.email, "full_name": user.full_name},
    )
    return TokenResponse(
        access_token=token,
        role=role.name,
        email=user.email,
        full_name=user.full_name,
    )


@router.post("/login", response_model=TokenResponse)
async def login_user(
    payload: LoginRequest,
    db: AsyncSession = Depends(get_db_session),
) -> TokenResponse:
    """Authenticate an investigator with email and password."""
    email_norm = payload.email.strip().lower()
    user = (
        await db.execute(select(User).where(User.email == email_norm))
    ).scalars().first()
    if user is None or not verify_password(payload.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account is deactivated.",
        )

    role = (
        await db.execute(select(Role).where(Role.id == user.role_id))
    ).scalar_one()

    db.add(
        AuditEvent(
            actor_user_id=user.id,
            action="auth.login",
            resource_type="user",
            resource_id=str(user.id),
            outcome="success",
        )
    )
    await db.commit()

    token = create_access_token(
        subject=str(user.id),
        role=role.name,
        extra_claims={"email": user.email, "full_name": user.full_name},
    )
    return TokenResponse(
        access_token=token,
        role=role.name,
        email=user.email,
        full_name=user.full_name,
    )


@router.get("/me")
async def get_current_user(
    claims: dict = Depends(require_roles()),
) -> dict:
    """Return authenticated investigator token claims."""
    return {
        "user_id": claims.get("sub"),
        "email": claims.get("email"),
        "full_name": claims.get("full_name"),
        "role": claims.get("role"),
    }

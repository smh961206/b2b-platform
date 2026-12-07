from datetime import UTC, datetime
from uuid import UUID, uuid4

from fastapi import APIRouter, Header, Request, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import CurrentContext, DatabaseSession
from app.api.responses import envelope
from app.core.config import get_settings
from app.core.exceptions import APIError, conflict, not_found
from app.core.rate_limit import login_attempt_limiter
from app.core.security import (
    create_access_token,
    hash_password,
    new_jti,
    new_session_times,
    sha256_text,
    verify_password,
)
from app.domain.enums import (
    InvitationStatus,
    MemberStatus,
    OrganizationStatus,
    OrganizationType,
    UserStatus,
)
from app.domain.iam.models import (
    AuthSession,
    MemberInvitation,
    MemberRole,
    OrganizationMember,
    Role,
    User,
)
from app.domain.organizations.models import BusinessRelationship, Organization
from app.modules.iam.schemas import (
    LoginRequest,
    LoginResponse,
    MemberInviteRequest,
    MemberRead,
    RegisterRequest,
    WeChatContactCreate,
)
from app.modules.iam.service import (
    build_me,
    get_member_roles,
)

router = APIRouter(prefix="/auth", tags=["auth"])
members_router = APIRouter(prefix="/members", tags=["members"])


def _set_session_cookie(response: Response, token: str, max_age: int) -> None:
    settings = get_settings()
    response.set_cookie(
        key="b2b_session",
        value=token,
        max_age=max_age,
        httponly=True,
        secure=settings.cookie_secure,
        samesite="lax",
        path="/",
    )


@router.post("/login")
def login(
    payload: LoginRequest,
    request: Request,
    response: Response,
    db: DatabaseSession,
) -> dict[str, object]:
    client_host = request.client.host if request.client else "unknown"
    rate_key = sha256_text(f"{payload.login_identifier}:{client_host}")[:32]
    attempts = login_attempt_limiter.increment(rate_key)
    if attempts > login_attempt_limiter.limit:
        raise APIError(429, "LOGIN_RATE_LIMITED", "登录尝试过多，请稍后再试")
    user = db.scalar(select(User).where(User.login_identifier == payload.login_identifier))
    if (
        user is None
        or user.status != UserStatus.ACTIVE
        or not verify_password(payload.password, user.password_hash)
    ):
        raise APIError(401, "INVALID_CREDENTIALS", "账号或密码错误")
    login_attempt_limiter.reset(rate_key)

    memberships = list(
        db.scalars(
            select(OrganizationMember)
            .join(Organization, Organization.id == OrganizationMember.org_id)
            .where(
                OrganizationMember.user_id == user.id,
                OrganizationMember.status == MemberStatus.ACTIVE,
                Organization.status == OrganizationStatus.ACTIVE,
            )
            .order_by(OrganizationMember.created_at.asc())
        )
    )
    if not memberships:
        raise APIError(403, "NO_WORKSPACE", "账户未加入有效企业")

    created_at, expires_at = new_session_times()
    session_id = uuid4()
    jti = new_jti()
    auth_session = AuthSession(
        id=session_id,
        user_id=user.id,
        jti=jti,
        auth_version=user.auth_version,
        created_at=created_at,
        expires_at=expires_at,
        last_seen_at=created_at,
        ip_hint=(request.client.host if request.client else None),
        user_agent_hint=(request.headers.get("user-agent") or "")[:255] or None,
    )
    user.last_login_at = created_at
    db.add(auth_session)
    db.commit()

    token = create_access_token(
        user_id=user.id,
        session_id=session_id,
        jti=jti,
        auth_version=user.auth_version,
        expires_at=expires_at,
    )
    _set_session_cookie(
        response,
        token,
        max_age=int((expires_at - datetime.now(UTC)).total_seconds()),
    )
    me = build_me(db, user.id, memberships[0].id)
    login_response = LoginResponse(access_token=token, expires_at=expires_at, me=me)
    return envelope(request, login_response.model_dump(mode="json"))


@router.post("/logout")
def logout(
    request: Request,
    response: Response,
    context: CurrentContext,
    db: DatabaseSession,
) -> dict[str, object]:
    context.session.revoked_at = datetime.now(UTC)
    db.commit()
    response.delete_cookie("b2b_session", path="/")
    return envelope(request, {"logged_out": True})


@router.get("/me")
def me(request: Request, context: CurrentContext, db: DatabaseSession) -> dict[str, object]:
    data = build_me(db, context.user.id, context.membership.id)
    return envelope(request, data.model_dump(mode="json"))


@router.post("/register")
def register(
    payload: RegisterRequest,
    request: Request,
    db: DatabaseSession,
) -> dict[str, object]:
    token_hash = sha256_text(payload.invitation_token)
    invitation = db.scalar(
        select(MemberInvitation).where(MemberInvitation.token_hash == token_hash)
    )
    now = datetime.now(UTC)
    invitation_expiry = (
        invitation.expires_at.replace(tzinfo=UTC)
        if invitation and invitation.expires_at.tzinfo is None
        else invitation.expires_at
        if invitation
        else None
    )
    if (
        invitation is None
        or invitation.status != InvitationStatus.PENDING
        or invitation_expiry is None
        or invitation_expiry <= now
    ):
        raise APIError(400, "INVALID_INVITATION", "邀请无效或已过期")
    if db.scalar(select(User).where(User.login_identifier == invitation.login_identifier)):
        raise conflict("登录账号已存在")

    roles = list(db.scalars(select(Role).where(Role.code.in_(invitation.role_codes))))
    if len(roles) != len(set(invitation.role_codes)):
        raise APIError(409, "ROLE_CONFIGURATION_CHANGED", "邀请岗位配置已变化，请联系管理员")

    user = User(
        login_identifier=invitation.login_identifier,
        password_hash=hash_password(payload.password),
        status=UserStatus.ACTIVE,
    )
    member = db.get(OrganizationMember, invitation.member_id)
    if member is None:
        raise not_found("成员")
    db.add(user)
    db.flush()
    member.user_id = user.id
    member.status = MemberStatus.ACTIVE
    member.name = payload.display_name or member.name
    for role in roles:
        db.add(
            MemberRole(
                member_id=member.id,
                role_id=role.id,
                valid_from=now,
                granted_by_member_id=invitation.invited_by_member_id,
            )
        )
    invitation.status = InvitationStatus.ACCEPTED
    invitation.accepted_at = now
    db.commit()
    return envelope(
        request,
        {
            "user_id": str(user.id),
            "member_id": str(member.id),
            "login_identifier": user.login_identifier,
        },
    )


@members_router.get("")
def list_members(
    request: Request,
    context: CurrentContext,
    db: DatabaseSession,
    org_id: UUID | None = None,
) -> dict[str, object]:
    if org_id is None:
        org_id = context.organization.id
    allowed_org = _authorize_member_read(db, context, org_id)
    members = list(
        db.scalars(
            select(OrganizationMember)
            .where(OrganizationMember.org_id == allowed_org.id)
            .order_by(OrganizationMember.created_at.asc())
        )
    )
    data = [
        MemberRead(
            id=member.id,
            org_id=member.org_id,
            name=member.name,
            title=member.title,
            status=member.status.value,
            roles=[role.code for role in get_member_roles(db, member.id)],
            has_login=member.user_id is not None,
            created_at=member.created_at,
        ).model_dump(mode="json")
        for member in members
    ]
    return envelope(request, data)


def _authorize_member_read(db: Session, context: CurrentContext, org_id: UUID) -> Organization:
    organization = db.get(Organization, org_id)
    if organization is None:
        raise not_found("企业")
    if org_id == context.organization.id:
        return organization
    if context.organization.org_type != OrganizationType.MERCHANT:
        raise not_found("企业")
    relationship = db.scalar(
        select(BusinessRelationship).where(
            BusinessRelationship.merchant_org_id == context.organization.id,
            BusinessRelationship.partner_org_id == org_id,
        )
    )
    if relationship is None:
        raise not_found("企业")
    return organization


@members_router.post("/invitations")
def create_invitation(
    payload: MemberInviteRequest,
    request: Request,
    context: CurrentContext,
    db: DatabaseSession,
    idempotency_key: str = Header(alias="Idempotency-Key"),
) -> dict[str, object]:
    from app.modules.iam.invitations import invite_member

    data = invite_member(
        db,
        context,
        payload=payload,
        idempotency_key=idempotency_key,
    )
    return envelope(request, data)


@members_router.post("/wechat-contacts")
def create_wechat_contact_member(
    payload: WeChatContactCreate,
    request: Request,
    context: CurrentContext,
    db: DatabaseSession,
    idempotency_key: str = Header(alias="Idempotency-Key"),
) -> dict[str, object]:
    from app.modules.iam.invitations import create_wechat_contact

    data = create_wechat_contact(
        db,
        context,
        payload=payload,
        idempotency_key=idempotency_key,
    )
    return envelope(request, data)


@members_router.patch("/{member_id}/status")
def update_member_status(
    member_id: UUID,
    payload: dict[str, str],
    request: Request,
    context: CurrentContext,
    db: DatabaseSession,
    idempotency_key: str = Header(alias="Idempotency-Key"),
) -> dict[str, object]:
    from app.modules.iam.invitations import change_member_status

    data = change_member_status(
        db,
        context,
        member_id=member_id,
        target_status=payload.get("status", ""),
        reason=payload.get("reason", ""),
        idempotency_key=idempotency_key,
    )
    return envelope(request, data)

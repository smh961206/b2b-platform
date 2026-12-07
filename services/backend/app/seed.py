from datetime import UTC, datetime

from sqlalchemy import select

from app.core.database import SessionLocal, engine
from app.core.security import hash_password, new_secret, sha256_text
from app.domain.base import Base
from app.domain.enums import (
    BindingStatus,
    DeviceStatus,
    EvidenceLevel,
    GroupMemberStatus,
    GroupStatus,
    MemberStatus,
    OrganizationStatus,
    OrganizationType,
    RelationshipDirection,
    RelationshipStatus,
    RobotStatus,
    RoleScope,
    StaffAssignmentStatus,
    TaskStatus,
    UserStatus,
    WeChatProvider,
)
from app.domain.iam.models import (
    MemberRole,
    OrganizationMember,
    Permission,
    Role,
    RolePermission,
    User,
)
from app.domain.models import (  # noqa: F401
    AgentDevice,
    BusinessRelationship,
    GroupMember,
    GroupPolicy,
    RobotAccount,
    RobotGroupAssignment,
    StaffAssignment,
    Task,
    WeChatBinding,
    WeChatGroup,
    WeChatIdentity,
)
from app.domain.organizations.models import Organization

DEMO_PASSWORD = "DemoPass123!"

PERMISSIONS = {
    "org.manage": "创建企业和合作关系",
    "org.read": "查看授权企业",
    "relationship.manage": "创建合作关系和分配人员",
    "relationship.read": "查看授权合作关系",
    "member.manage": "邀请、停用及维护企业成员",
    "member.read": "查看授权企业成员",
    "wechat.manage": "管理群证据、设备和激活",
    "wechat.bind": "发起并验证个人微信绑定",
    "wechat.read": "查看授权企业专属群",
    "wechat.send": "创建受控外部发送任务",
    "audit.read": "查看脱敏审计和事件状态",
    "task.read": "查看授权业务待办",
}

ROLE_DEFINITIONS = {
    "internal_admin": (
        "内部管理员",
        RoleScope.INTERNAL,
        set(PERMISSIONS),
    ),
    "business": (
        "业务对接",
        RoleScope.INTERNAL,
        {
            "org.read",
            "relationship.read",
            "member.read",
            "wechat.bind",
            "wechat.read",
            "task.read",
        },
    ),
    "finance": (
        "财务",
        RoleScope.INTERNAL,
        {
            "org.read",
            "relationship.read",
            "member.read",
            "wechat.bind",
            "wechat.read",
            "audit.read",
            "task.read",
        },
    ),
    "support": (
        "支持",
        RoleScope.INTERNAL,
        {
            "org.read",
            "relationship.read",
            "member.read",
            "wechat.bind",
            "wechat.read",
            "task.read",
        },
    ),
    "supplier_admin": (
        "供应商企业管理员",
        RoleScope.SUPPLIER,
        {
            "relationship.read",
            "member.manage",
            "member.read",
            "wechat.bind",
            "wechat.read",
            "task.read",
        },
    ),
    "supplier_quoter": (
        "供应商报价员",
        RoleScope.SUPPLIER,
        {"relationship.read", "member.read", "wechat.bind", "wechat.read", "task.read"},
    ),
    "supplier_shipper": (
        "供应商发货员",
        RoleScope.SUPPLIER,
        {"relationship.read", "member.read", "wechat.bind", "wechat.read", "task.read"},
    ),
    "supplier_finance": (
        "供应商财务",
        RoleScope.SUPPLIER,
        {"relationship.read", "member.read", "wechat.bind", "wechat.read", "task.read"},
    ),
    "customer_admin": (
        "采购商企业管理员",
        RoleScope.CUSTOMER,
        {
            "relationship.read",
            "member.manage",
            "member.read",
            "wechat.bind",
            "wechat.read",
            "task.read",
        },
    ),
    "customer_buyer": (
        "采购员",
        RoleScope.CUSTOMER,
        {"relationship.read", "member.read", "wechat.bind", "wechat.read", "task.read"},
    ),
    "customer_finance": (
        "采购商财务",
        RoleScope.CUSTOMER,
        {"relationship.read", "member.read", "wechat.bind", "wechat.read", "task.read"},
    ),
    "customer_receiver": (
        "收货员",
        RoleScope.CUSTOMER,
        {"relationship.read", "member.read", "wechat.bind", "wechat.read", "task.read"},
    ),
}


def ensure_permission(db, code: str) -> Permission:
    item = db.scalar(select(Permission).where(Permission.code == code))
    if item is None:
        item = Permission(code=code, description=PERMISSIONS[code])
        db.add(item)
        db.flush()
    return item


def ensure_roles(db) -> dict[str, Role]:
    permission_map = {code: ensure_permission(db, code) for code in PERMISSIONS}
    roles: dict[str, Role] = {}
    for code, (name, scope, permissions) in ROLE_DEFINITIONS.items():
        role = db.scalar(select(Role).where(Role.code == code))
        if role is None:
            role = Role(code=code, name=name, scope=scope, description=name)
            db.add(role)
            db.flush()
        existing = set(
            db.scalars(
                select(Permission.code)
                .join(RolePermission, RolePermission.permission_id == Permission.id)
                .where(RolePermission.role_id == role.id)
            )
        )
        for permission_code in permissions - existing:
            db.add(
                RolePermission(
                    role_id=role.id,
                    permission_id=permission_map[permission_code].id,
                )
            )
        roles[code] = role
    return roles


def ensure_organization(db, name: str, org_type: OrganizationType) -> Organization:
    organization = db.scalar(
        select(Organization).where(
            Organization.name == name,
            Organization.org_type == org_type,
        )
    )
    if organization is None:
        organization = Organization(
            name=name,
            legal_name=f"{name}（合成测试主体）",
            org_type=org_type,
            status=OrganizationStatus.ACTIVE,
        )
        db.add(organization)
        db.flush()
    return organization


def ensure_user_member(
    db,
    *,
    organization: Organization,
    name: str,
    login: str,
    role: Role,
    title: str,
) -> OrganizationMember:
    user = db.scalar(select(User).where(User.login_identifier == login))
    if user is None:
        user = User(
            login_identifier=login,
            password_hash=hash_password(DEMO_PASSWORD),
            status=UserStatus.ACTIVE,
        )
        db.add(user)
        db.flush()
    member = db.scalar(
        select(OrganizationMember).where(
            OrganizationMember.org_id == organization.id,
            OrganizationMember.user_id == user.id,
        )
    )
    if member is None:
        member = OrganizationMember(
            org_id=organization.id,
            user_id=user.id,
            name=name,
            title=title,
            status=MemberStatus.ACTIVE,
        )
        db.add(member)
        db.flush()
    assigned = db.scalar(
        select(MemberRole).where(
            MemberRole.member_id == member.id,
            MemberRole.role_id == role.id,
        )
    )
    if assigned is None:
        db.add(
            MemberRole(
                member_id=member.id,
                role_id=role.id,
                valid_from=datetime.now(UTC),
            )
        )
    return member


def ensure_relationship(
    db,
    *,
    merchant: Organization,
    partner: Organization,
    direction: RelationshipDirection,
    code: str,
) -> BusinessRelationship:
    relationship = db.scalar(
        select(BusinessRelationship).where(
            BusinessRelationship.merchant_org_id == merchant.id,
            BusinessRelationship.partner_org_id == partner.id,
            BusinessRelationship.direction == direction,
        )
    )
    if relationship is None:
        relationship = BusinessRelationship(
            merchant_org_id=merchant.id,
            partner_org_id=partner.id,
            direction=direction,
            status=RelationshipStatus.ACTIVE,
            code=code,
        )
        db.add(relationship)
        db.flush()
    task = db.scalar(
        select(Task).where(
            Task.relationship_id == relationship.id,
            Task.type == "GROUP_PROVISION",
        )
    )
    if task is None:
        task = Task(
            merchant_org_id=merchant.id,
            relationship_id=relationship.id,
            type="GROUP_PROVISION",
            subject_type="relationship",
            subject_id=str(relationship.id),
            status=TaskStatus.OPEN,
            priority=20,
            payload={"checklist": ["建立合成 Mock 群并核验成员、设备和绑定"]},
        )
        db.add(task)
        db.flush()
    return relationship


def ensure_identity_binding(
    db, *, member: OrganizationMember, display_name: str, external_id: str
) -> WeChatIdentity:
    identity = db.scalar(
        select(WeChatIdentity).where(
            WeChatIdentity.provider == WeChatProvider.WECHAT,
            WeChatIdentity.stable_external_id == external_id,
        )
    )
    if identity is None:
        identity = WeChatIdentity(
            provider=WeChatProvider.WECHAT,
            stable_external_id=external_id,
            display_name=display_name,
            evidence_level=EvidenceLevel.VERIFIED_EXTERNAL_ID,
        )
        db.add(identity)
        db.flush()
    binding = db.scalar(
        select(WeChatBinding).where(
            WeChatBinding.identity_id == identity.id,
            WeChatBinding.member_id == member.id,
        )
    )
    if binding is None:
        binding = WeChatBinding(
            identity_id=identity.id,
            member_id=member.id,
            status=BindingStatus.ACTIVE,
            verification_method="SEED_SYNTHETIC",
            verified_at=datetime.now(UTC),
        )
        db.add(binding)
        db.flush()
    return identity


def ensure_mock_group(
    db,
    *,
    relationship: BusinessRelationship,
    internal_member: OrganizationMember,
    partner_member: OrganizationMember,
    robot: RobotAccount,
    device: AgentDevice,
    display_name: str,
    external_ref: str,
) -> WeChatGroup:
    group = db.scalar(
        select(WeChatGroup).where(
            WeChatGroup.relationship_id == relationship.id,
            WeChatGroup.status == GroupStatus.ACTIVE,
        )
    )
    if group is None:
        group = WeChatGroup(
            relationship_id=relationship.id,
            provider_group_ref=external_ref,
            display_name=display_name,
            status=GroupStatus.ACTIVE,
            verified_at=datetime.now(UTC),
            verified_by_member_id=internal_member.id,
            created_by_member_id=internal_member.id,
        )
        db.add(group)
        db.flush()
    internal_identity = ensure_identity_binding(
        db,
        member=internal_member,
        display_name=f"{internal_member.name}（合成微信）",
        external_id=f"mock-wx-{internal_member.id}",
    )
    partner_identity = ensure_identity_binding(
        db,
        member=partner_member,
        display_name=f"{partner_member.name}（合成微信）",
        external_id=f"mock-wx-{partner_member.id}",
    )
    for identity, member in (
        (internal_identity, internal_member),
        (partner_identity, partner_member),
    ):
        item = db.scalar(
            select(GroupMember).where(
                GroupMember.group_id == group.id,
                GroupMember.identity_id == identity.id,
            )
        )
        if item is None:
            db.add(
                GroupMember(
                    group_id=group.id,
                    identity_id=identity.id,
                    member_id=member.id,
                    status=GroupMemberStatus.VERIFIED,
                    joined_at=datetime.now(UTC),
                )
            )
    policy = db.scalar(select(GroupPolicy).where(GroupPolicy.group_id == group.id))
    if policy is None:
        db.add(
            GroupPolicy(
                group_id=group.id,
                automation_mode="L1",
                allowed_actions=["listen", "human_reply"],
                limits={"max_automatic_messages_per_hour": 0},
            )
        )
    assignment = db.scalar(
        select(RobotGroupAssignment).where(
            RobotGroupAssignment.group_id == group.id,
            RobotGroupAssignment.device_id == device.id,
        )
    )
    if assignment is None:
        db.add(
            RobotGroupAssignment(
                group_id=group.id,
                robot_id=robot.id,
                device_id=device.id,
                primary_flag=True,
                active=True,
            )
        )
    if group.status == GroupStatus.ACTIVE:
        for task in db.scalars(
            select(Task).where(
                Task.relationship_id == relationship.id,
                Task.type == "GROUP_PROVISION",
            )
        ):
            task.status = TaskStatus.RESOLVED
            task.resolution = {"group_id": str(group.id), "mode": "synthetic_mock"}
    return group


def seed_demo() -> None:
    Base.metadata.create_all(engine)
    with SessionLocal() as db:
        roles = ensure_roles(db)
        merchant = ensure_organization(db, "鼎昇供应链演示", OrganizationType.MERCHANT)
        supplier = ensure_organization(db, "华材工业演示", OrganizationType.PARTNER)
        customer = ensure_organization(db, "远航制造演示", OrganizationType.PARTNER)

        internal_admin = ensure_user_member(
            db,
            organization=merchant,
            name="演示管理员",
            login="admin@demo.local",
            role=roles["internal_admin"],
            title="平台管理员",
        )
        ensure_user_member(
            db,
            organization=merchant,
            name="演示业务",
            login="business@demo.local",
            role=roles["business"],
            title="业务对接",
        )
        ensure_user_member(
            db,
            organization=merchant,
            name="演示财务",
            login="finance@demo.local",
            role=roles["finance"],
            title="财务",
        )
        supplier_admin = ensure_user_member(
            db,
            organization=supplier,
            name="供应商管理员",
            login="supplier@demo.local",
            role=roles["supplier_admin"],
            title="企业管理员",
        )
        ensure_user_member(
            db,
            organization=supplier,
            name="供应商报价员",
            login="supplier.quote@demo.local",
            role=roles["supplier_quoter"],
            title="报价",
        )
        customer_admin = ensure_user_member(
            db,
            organization=customer,
            name="采购商管理员",
            login="customer@demo.local",
            role=roles["customer_admin"],
            title="企业管理员",
        )
        ensure_user_member(
            db,
            organization=customer,
            name="采购员",
            login="customer.buyer@demo.local",
            role=roles["customer_buyer"],
            title="采购",
        )

        supplier_relationship = ensure_relationship(
            db,
            merchant=merchant,
            partner=supplier,
            direction=RelationshipDirection.SUPPLIER,
            code="SUP-DEMO-001",
        )
        customer_relationship = ensure_relationship(
            db,
            merchant=merchant,
            partner=customer,
            direction=RelationshipDirection.CUSTOMER,
            code="CUS-DEMO-001",
        )
        for relationship in (supplier_relationship, customer_relationship):
            assignment = db.scalar(
                select(StaffAssignment).where(
                    StaffAssignment.relationship_id == relationship.id,
                    StaffAssignment.internal_member_id == internal_admin.id,
                    StaffAssignment.duty == "owner",
                )
            )
            if assignment is None:
                db.add(
                    StaffAssignment(
                        relationship_id=relationship.id,
                        internal_member_id=internal_admin.id,
                        duty="owner",
                        primary_flag=True,
                        status=StaffAssignmentStatus.ACTIVE,
                        effective_from=datetime.now(UTC),
                    )
                )

        robot = db.scalar(
            select(RobotAccount).where(
                RobotAccount.merchant_org_id == merchant.id,
                RobotAccount.name == "合成 Mock 机器人",
            )
        )
        if robot is None:
            robot = RobotAccount(
                merchant_org_id=merchant.id,
                name="合成 Mock 机器人",
                status=RobotStatus.ACTIVE,
            )
            db.add(robot)
            db.flush()
        device = db.scalar(
            select(AgentDevice).where(
                AgentDevice.robot_id == robot.id,
                AgentDevice.name == "Synthetic Mock Agent",
            )
        )
        raw_device_key: str | None = None
        if device is None:
            raw_device_key = new_secret("dev_")
            device = AgentDevice(
                robot_id=robot.id,
                name="Synthetic Mock Agent",
                device_key_fingerprint=sha256_text(raw_device_key),
                capabilities={
                    "mock": True,
                    "send_text": True,
                    "send_file": True,
                    "create_group": False,
                },
                software_version="0.1.0",
                wechat_version="mock",
                status=DeviceStatus.OFFLINE,
            )
            db.add(device)
            db.flush()

        ensure_mock_group(
            db,
            relationship=supplier_relationship,
            internal_member=internal_admin,
            partner_member=supplier_admin,
            robot=robot,
            device=device,
            display_name="鼎昇 × 华材 · 上游演示群",
            external_ref="mock-group-supplier-demo",
        )
        ensure_mock_group(
            db,
            relationship=customer_relationship,
            internal_member=internal_admin,
            partner_member=customer_admin,
            robot=robot,
            device=device,
            display_name="鼎昇 × 远航 · 下游演示群",
            external_ref="mock-group-customer-demo",
        )
        db.commit()
        print("演示数据已就绪。")
        print("登录账号：admin@demo.local / supplier@demo.local / customer@demo.local")
        print(f"统一演示密码：{DEMO_PASSWORD}")
        if raw_device_key:
            print(f"Mock Agent 设备密钥（仅本次输出，勿提交）：{raw_device_key}")


if __name__ == "__main__":
    seed_demo()

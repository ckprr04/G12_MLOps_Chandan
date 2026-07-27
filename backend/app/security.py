from dataclasses import dataclass

from fastapi import Depends, Header

from app.config import get_settings
from app.domain.errors import AppError


@dataclass(frozen=True)
class Principal:
    user_id: str
    tenant_id: str
    roles: frozenset[str]


def get_principal(
    x_user_id: str = Header(default="demo-admin", alias="X-User-ID"),
    x_tenant_id: str | None = Header(default=None, alias="X-Tenant-ID"),
    x_roles: str = Header(
        default="viewer,model_author,validator,approver,deployer,production_operator,admin",
        alias="X-Roles",
    ),
) -> Principal:
    settings = get_settings()
    tenant_id = x_tenant_id or settings.default_tenant_id
    roles = frozenset(role.strip().lower() for role in x_roles.split(",") if role.strip())
    return Principal(user_id=x_user_id, tenant_id=tenant_id, roles=roles)


def require_roles(*required: str):
    normalized = {role.lower() for role in required}

    def dependency(principal: Principal = Depends(get_principal)) -> Principal:
        if "admin" not in principal.roles and not principal.roles.intersection(normalized):
            raise AppError(
                "FORBIDDEN",
                "The current user does not have permission for this operation.",
                status_code=403,
                details={"required_roles": sorted(normalized)},
            )
        return principal

    return dependency

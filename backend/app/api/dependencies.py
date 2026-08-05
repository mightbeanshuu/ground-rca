from typing import Annotated

from fastapi import Depends, Header, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.domain.contracts import TenantContext


def get_session(request: Request):
    yield from request.app.state.database.session()


SessionDependency = Annotated[Session, Depends(get_session)]


def get_tenant_context(
    x_demo_tenant: Annotated[str | None, Header()] = None,
    x_demo_role: Annotated[str | None, Header()] = None,
) -> TenantContext:
    if not x_demo_tenant or not x_demo_role:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="MVP requests require X-Demo-Tenant and X-Demo-Role headers.",
        )
    return TenantContext(tenant_id=x_demo_tenant, role=x_demo_role)


TenantDependency = Annotated[TenantContext, Depends(get_tenant_context)]

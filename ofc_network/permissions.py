from accounts.permissions import can_access
from accounts.roles import (
    ROLE_DIRECTOR,
    ROLE_ENGINEER,
    ROLE_OPERATIONS,
    ROLE_PROJECT_MANAGER,
    ROLE_SUPERVISOR,
    ROLE_TECHNICIAN,
    user_role,
)

MODULE_OFC_NETWORK = 'ofc_network'

_MANAGE_ROLES = (
    ROLE_DIRECTOR,
    ROLE_OPERATIONS,
    ROLE_PROJECT_MANAGER,
    ROLE_SUPERVISOR,
    ROLE_ENGINEER,
    ROLE_TECHNICIAN,
)


def can_view_ofc(user):
    if not user or not user.is_authenticated:
        return False
    if can_access(user, MODULE_OFC_NETWORK):
        return True
    from accounts.roles import is_field_staff
    if is_field_staff(getattr(user, 'role', None)):
        return True
    return user_role(user) in _MANAGE_ROLES


def can_manage_ofc(user):
    if not user or not user.is_authenticated:
        return False
    if user.is_superuser:
        return True
    if not can_view_ofc(user):
        return False
    return user_role(user) in _MANAGE_ROLES

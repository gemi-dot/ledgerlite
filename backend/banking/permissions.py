"""
Three roles:
    Admin     a staff user (is_staff). Runs the batch, sees everything.
    Teller    a user in the "Teller" group. Enters transactions.
    Customer  a user with a Customer profile. Sees only their own accounts.
"""

from rest_framework.permissions import BasePermission

TELLER_GROUP = "Teller"


def is_admin(user) -> bool:
    return user.is_authenticated and user.is_staff


def is_teller(user) -> bool:
    return user.is_authenticated and user.groups.filter(name=TELLER_GROUP).exists()


def role_of(user) -> str:
    if is_admin(user):
        return "admin"
    if is_teller(user):
        return "teller"
    if hasattr(user, "customer"):
        return "customer"
    return "none"


class IsBankAdmin(BasePermission):
    message = "Only an admin can do this."

    def has_permission(self, request, view):
        return is_admin(request.user)


class IsTellerOrAdmin(BasePermission):
    message = "Only a teller or an admin can do this."

    def has_permission(self, request, view):
        return is_teller(request.user) or is_admin(request.user)

from rest_framework.permissions import SAFE_METHODS, BasePermission

from .models import Role


def user_has(request, minimum):
    user = request.user
    return bool(user and user.is_authenticated and user.has_role(minimum))


class ReadOnlyOrRole(BasePermission):
    """Lecture ouverte à tous ; écriture réservée à `write_role` et au-dessus.

    La vue peut définir `write_role` (par défaut : prêtre) et
    `delete_role` (par défaut : identique à write_role).
    """

    def has_permission(self, request, view):
        if request.method in SAFE_METHODS:
            return True
        write_role = getattr(view, 'write_role', Role.PRETRE)
        if request.method == 'DELETE':
            return user_has(request, getattr(view, 'delete_role', write_role))
        return user_has(request, write_role)


class IsSecretariat(BasePermission):
    def has_permission(self, request, view):
        return user_has(request, Role.SECRETARIAT)


class IsClergy(BasePermission):
    def has_permission(self, request, view):
        return user_has(request, Role.PRETRE)


class IsDirection(BasePermission):
    """Administrateur ou curé."""

    def has_permission(self, request, view):
        return user_has(request, Role.ADMIN)


IsCure = IsDirection

from rest_framework.permissions import SAFE_METHODS, BasePermission


def is_admin(user):
    return user.is_authenticated and (user.is_superuser or user.role == user.Role.ADMIN)


class IsAdminOrReadOnly(BasePermission):
    """Anyone can read; only admins can write."""

    def has_permission(self, request, view):
        if request.method in SAFE_METHODS:
            return True
        return is_admin(request.user)
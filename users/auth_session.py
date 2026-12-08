"""Сессионная аутентификация (AuthCredentials) для панели и витрины."""

from __future__ import annotations

from dataclasses import dataclass

from django.http import HttpRequest

from users.constants import ROLE_GHOST, STAFF_ROLES
from users.models import AuthCredentials

SESSION_USER_KEY = 'magtech_user_id'


def login_user(request: HttpRequest, user: AuthCredentials) -> None:
    request.session.cycle_key()  # защита от фиксации сессии
    request.session[SESSION_USER_KEY] = user.id_user


def logout_user(request: HttpRequest) -> None:
    request.session.flush()


def get_current_user(request: HttpRequest) -> AuthCredentials | None:
    cached = getattr(request, '_magtech_user', False)
    if cached is not False:
        return cached
    user = None
    user_id = request.session.get(SESSION_USER_KEY)
    if user_id:
        user = AuthCredentials.objects.filter(pk=user_id, is_active=True).first()
    request._magtech_user = user
    return user


def get_panel_user(request: HttpRequest) -> AuthCredentials | None:
    user = get_current_user(request)
    if user is None or user.user_role not in STAFF_ROLES or user.user_role == ROLE_GHOST:
        return None
    return user


@dataclass(frozen=True)
class AuthAttempt:
    """Результат попытки входа: либо user, либо user-facing error."""

    user: AuthCredentials | None = None
    error: str | None = None
    blocked: bool = False  # учетка найдена, пароль верен, но is_active=False


def _blocked_message(user: AuthCredentials) -> str:
    reason = (user.deactivation_reason or '').strip()
    if reason:
        return f'Учетная запись заблокирована. Основание: {reason}'
    return 'Учетная запись заблокирована. Основание не указано.'


def attempt_login(email: str, password: str, *, staff_only: bool = True,
                  generic_error: str = 'Неверный email или пароль.') -> AuthAttempt:
    """Проверка email/пароля с отдельным сообщением для заблокированной учетки.

    Сообщение о блокировке показывается только если пароль верный - иначе
    остается общий текст (без утечки факта существования email).
    """
    email = (email or '').strip()
    try:
        user = AuthCredentials.objects.get(email__iexact=email)
    except AuthCredentials.DoesNotExist:
        AuthCredentials().set_password(password)  # выравнивание времени ответа
        return AuthAttempt(error=generic_error)

    if user.user_role == ROLE_GHOST:
        return AuthAttempt(error=generic_error)
    if staff_only and user.user_role not in STAFF_ROLES:
        return AuthAttempt(error=generic_error)
    if not user.check_password(password):
        return AuthAttempt(error=generic_error)
    if not user.is_active:
        return AuthAttempt(error=_blocked_message(user), blocked=True)
    return AuthAttempt(user=user)


def authenticate_credentials(email: str, password: str, *, staff_only: bool = True) -> AuthCredentials | None:
    return attempt_login(email, password, staff_only=staff_only).user

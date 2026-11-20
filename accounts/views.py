from django.conf import settings
from django.db.models import Q
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import api_view, permission_classes, throttle_classes
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework_simplejwt.tokens import RefreshToken

from .models import Role, User
from .permissions import IsCure
from .serializers import MeSerializer, UserAdminSerializer


class AuthThrottle(ScopedRateThrottle):
    scope = 'auth'

    def get_cache_key(self, request, view):
        return self.cache_format % {'scope': self.scope, 'ident': self.get_ident(request)}


def _tokens_for(user):
    refresh = RefreshToken.for_user(user)
    return {
        'access': str(refresh.access_token),
        'refresh': str(refresh),
        'user': MeSerializer(user).data,
    }


def _get_or_create_user(email, first_name='', last_name='', google_sub=None, avatar_url=''):
    email = email.strip().lower()
    user = None
    if google_sub:
        user = User.objects.filter(google_sub=google_sub).first()
    if user is None:
        user = User.objects.filter(email__iexact=email).first()

    if user is None:
        role = Role.ADMIN if email in settings.BOOTSTRAP_ADMIN_EMAILS else Role.PAROISSIEN
        user = User(username=email, email=email, role=role)
        user.set_unusable_password()

    if google_sub and not user.google_sub:
        user.google_sub = google_sub
    if first_name and not user.first_name:
        user.first_name = first_name
    if last_name and not user.last_name:
        user.last_name = last_name
    if avatar_url:
        user.avatar_url = avatar_url
    # Un e-mail ajouté après coup à BOOTSTRAP_ADMIN_EMAILS est promu à la connexion suivante
    # (sans jamais rétrograder le curé).
    if email in settings.BOOTSTRAP_ADMIN_EMAILS and user.role not in (Role.ADMIN, Role.CURE):
        user.role = Role.ADMIN
    user.save()
    return user


@api_view(['POST'])
@permission_classes([AllowAny])
@throttle_classes([AuthThrottle])
def google_login(request):
    """Échange le jeton d'identité Google (credential) contre des jetons JWT du site."""
    credential = request.data.get('credential')
    if not credential:
        return Response({'detail': 'Jeton Google manquant.'}, status=status.HTTP_400_BAD_REQUEST)
    if not settings.GOOGLE_CLIENT_ID:
        return Response(
            {'detail': 'La connexion Google n’est pas configurée sur le serveur (GOOGLE_CLIENT_ID).'},
            status=status.HTTP_503_SERVICE_UNAVAILABLE,
        )

    from google.auth.transport import requests as google_requests
    from google.oauth2 import id_token

    try:
        info = id_token.verify_oauth2_token(credential, google_requests.Request(), settings.GOOGLE_CLIENT_ID)
    except ValueError:
        return Response({'detail': 'Jeton Google invalide ou expiré.'}, status=status.HTTP_401_UNAUTHORIZED)

    if not info.get('email') or not info.get('email_verified'):
        return Response({'detail': 'Adresse Google non vérifiée.'}, status=status.HTTP_401_UNAUTHORIZED)

    user = _get_or_create_user(
        email=info['email'],
        first_name=info.get('given_name', ''),
        last_name=info.get('family_name', ''),
        google_sub=info['sub'],
        avatar_url=info.get('picture', ''),
    )
    if not user.is_active:
        return Response({'detail': 'Ce compte a été désactivé.'}, status=status.HTTP_403_FORBIDDEN)
    return Response(_tokens_for(user))


@api_view(['POST'])
@permission_classes([AllowAny])
@throttle_classes([AuthThrottle])
def dev_login(request):
    """Connexion de test par e-mail, sans Google. N'existe qu'en local (DEBUG + DEV_LOGIN_ENABLED)."""
    if not settings.DEV_LOGIN_ENABLED:
        return Response({'detail': 'Introuvable.'}, status=status.HTTP_404_NOT_FOUND)
    email = (request.data.get('email') or '').strip().lower()
    if '@' not in email:
        return Response({'detail': 'Adresse e-mail requise.'}, status=status.HTTP_400_BAD_REQUEST)
    user = _get_or_create_user(email=email, first_name=request.data.get('name', ''))
    role = request.data.get('role')
    if role in Role.values:
        if role == Role.CURE and User.objects.filter(role=Role.CURE).exclude(pk=user.pk).exists():
            role = Role.ADMIN  # un seul curé, même en mode test
        user.role = role
        user.save(update_fields=['role'])
    return Response(_tokens_for(user))


@api_view(['GET'])
@permission_classes([AllowAny])
def auth_config(request):
    """Indique au front-end les modes de connexion disponibles."""
    return Response({
        'google_client_id': settings.GOOGLE_CLIENT_ID,
        'dev_login': settings.DEV_LOGIN_ENABLED,
    })


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def me(request):
    return Response(MeSerializer(request.user).data)


class UserViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, mixins.UpdateModelMixin, viewsets.GenericViewSet):
    """Gestion des utilisateurs, réservée au curé."""

    serializer_class = UserAdminSerializer
    permission_classes = [IsCure]

    def get_queryset(self):
        qs = User.objects.all()
        search = self.request.query_params.get('q')
        if search:
            qs = qs.filter(Q(email__icontains=search) | Q(first_name__icontains=search) | Q(last_name__icontains=search))
        role = self.request.query_params.get('role')
        if role:
            qs = qs.filter(role=role)
        return qs

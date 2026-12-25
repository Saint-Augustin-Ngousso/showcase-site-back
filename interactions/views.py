from django.db.models import F
from rest_framework import mixins, serializers, status, viewsets
from rest_framework.decorators import action, api_view, permission_classes, throttle_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle

from accounts.models import Role
from accounts.permissions import IsClergy, IsSecretariat, user_has
from content import models as cm

from .models import ContactRequest, PrayerIntention, Testimonial
from . import serializers as s


class PublicSubmitThrottle(ScopedRateThrottle):
    scope = 'public_submit'

    def get_cache_key(self, request, view):
        return self.cache_format % {'scope': self.scope, 'ident': self.get_ident(request)}


def _author(request, given):
    if given:
        return given.strip()[:100]
    if request.user.is_authenticated:
        return request.user.first_name or request.user.display_name
    return ''


class PrayerIntentionViewSet(viewsets.ModelViewSet):
    """Mur de prière.

    - GET (public) : intentions publiques non masquées, les plus récentes.
    - GET ?scope=all (prêtres, curé) : toutes, y compris les intentions privées.
    - POST (tous, même sans compte) : confier une intention, publique ou privée.
    - POST /{id}/pray/ (tous) : « je prie aussi ».
    - PATCH (prêtres, curé) : masquer / réafficher. DELETE (prêtres, curé).
    """

    http_method_names = ['get', 'post', 'patch', 'delete', 'head', 'options']

    def get_queryset(self):
        qs = PrayerIntention.objects.select_related('user')
        if self.request.query_params.get('scope') == 'all' and user_has(self.request, Role.PRETRE):
            return qs
        if self.action in ('pray',):
            return qs.filter(is_public=True, hidden=False)
        if user_has(self.request, Role.PRETRE) and self.action in ('partial_update', 'destroy', 'retrieve'):
            return qs
        return qs.filter(is_public=True, hidden=False)[:100] if self.action == 'list' else qs.filter(
            is_public=True, hidden=False
        )

    def get_serializer_class(self):
        if self.action == 'create':
            return s.IntentionCreateSerializer
        if user_has(self.request, Role.PRETRE) and self.request.query_params.get('scope') == 'all':
            return s.StaffIntentionSerializer
        if self.action == 'partial_update':
            return s.StaffIntentionSerializer
        return s.PublicIntentionSerializer

    def get_permissions(self):
        if self.action in ('partial_update', 'destroy'):
            return [IsClergy()]
        return [AllowAny()]

    def get_throttles(self):
        if self.action in ('create', 'pray'):
            return [PublicSubmitThrottle()]
        return []

    def perform_create(self, serializer):
        user = self.request.user if self.request.user.is_authenticated else None
        serializer.save(user=user, author_name=_author(self.request, serializer.validated_data.get('author_name')))

    @action(detail=True, methods=['post'])
    def pray(self, request, pk=None):
        intention = self.get_object()
        PrayerIntention.objects.filter(pk=intention.pk).update(prayed_count=F('prayed_count') + 1)
        intention.refresh_from_db()
        return Response({'prayed_count': intention.prayed_count})


class TestimonialViewSet(viewsets.ModelViewSet):
    """Témoignages : envoi public (en attente), validation et suppression par les prêtres."""

    http_method_names = ['get', 'post', 'patch', 'delete', 'head', 'options']

    def get_queryset(self):
        if user_has(self.request, Role.SECRETARIAT):
            qs = Testimonial.objects.all()
            if self.request.query_params.get('status'):
                qs = qs.filter(status=self.request.query_params['status'])
            return qs
        return Testimonial.objects.filter(status=Testimonial.Status.PUBLISHED)

    def get_serializer_class(self):
        return s.TestimonialCreateSerializer if self.action == 'create' else s.TestimonialStaffSerializer

    def get_permissions(self):
        if self.action in ('partial_update', 'destroy'):
            return [IsClergy()]
        return [AllowAny()]

    def get_throttles(self):
        return [PublicSubmitThrottle()] if self.action == 'create' else []

    def perform_create(self, serializer):
        user = self.request.user if self.request.user.is_authenticated else None
        serializer.save(user=user, status=Testimonial.Status.PENDING)


class ContactRequestViewSet(mixins.CreateModelMixin, mixins.ListModelMixin, mixins.RetrieveModelMixin,
                            mixins.UpdateModelMixin, mixins.DestroyModelMixin, viewsets.GenericViewSet):
    """Boîte de réception des formulaires.

    Le secrétariat voit les messages, demandes de sacrement et propositions de
    service ; les demandes « parler à un prêtre » ne sont visibles que des prêtres.
    """

    http_method_names = ['get', 'post', 'patch', 'delete', 'head', 'options']

    def get_queryset(self):
        qs = ContactRequest.objects.select_related('handled_by')
        if not user_has(self.request, Role.PRETRE):
            qs = qs.exclude(kind=ContactRequest.Kind.PRETRE)
        params = self.request.query_params
        if params.get('kind'):
            qs = qs.filter(kind=params['kind'])
        if params.get('state'):
            qs = qs.filter(state=params['state'])
        return qs

    def get_serializer_class(self):
        return s.ContactRequestCreateSerializer if self.action == 'create' else s.ContactRequestStaffSerializer

    def get_permissions(self):
        if self.action == 'create':
            return [AllowAny()]
        if self.action == 'destroy':
            return [IsClergy()]
        return [IsSecretariat()]

    def get_throttles(self):
        return [PublicSubmitThrottle()] if self.action == 'create' else []

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = request.user if request.user.is_authenticated else None
        extra = {}
        if serializer.validated_data.get('kind') == ContactRequest.Kind.ENSEIGNEMENT:
            # Une demande d'enseignement est signée : on sait qui la fait.
            if not user:
                return Response({'detail': 'Connectez-vous pour proposer un sujet d’enseignement.'},
                                status=status.HTTP_401_UNAUTHORIZED)
            extra = {'name': user.display_name, 'contact': serializer.validated_data.get('contact') or user.email}
        serializer.save(user=user, **extra)
        # Le visiteur ne reçoit qu'un accusé de réception, jamais le contenu des autres demandes.
        return Response({'id': serializer.instance.id, 'ok': True}, status=status.HTTP_201_CREATED)

    def perform_update(self, serializer):
        serializer.save(handled_by=self.request.user)


class FaithQuestionAskSerializer(serializers.Serializer):
    question = serializers.CharField(max_length=2000)
    prenom = serializers.CharField(max_length=100, required=False, allow_blank=True)
    website = serializers.CharField(required=False, allow_blank=True)


@api_view(['POST'])
@permission_classes([AllowAny])
@throttle_classes([PublicSubmitThrottle])
def ask_faith_question(request):
    """Question d'un visiteur : enregistrée « en attente », publiée quand un prêtre y répond."""
    serializer = FaithQuestionAskSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    if serializer.validated_data.get('website'):
        return Response({'detail': 'Envoi refusé.'}, status=status.HTTP_400_BAD_REQUEST)
    question = cm.FaithQuestion.objects.create(
        question=serializer.validated_data['question'].strip(),
        asked_by=_author(request, serializer.validated_data.get('prenom')),
        status=cm.Status.PENDING,
        order=1000,
    )
    return Response({'id': question.id, 'ok': True}, status=status.HTTP_201_CREATED)


@api_view(['GET'])
@permission_classes([IsSecretariat])
def dashboard(request):
    """Compteurs de l'espace d'administration : ce qui attend une action."""
    pending = cm.Status.PENDING
    requests = ContactRequest.objects.filter(state=ContactRequest.State.NEW)
    if not user_has(request, Role.PRETRE):
        requests = requests.exclude(kind=ContactRequest.Kind.PRETRE)
    data = {
        'pending': {
            'news': cm.News.objects.filter(status=pending).count(),
            'events': cm.Event.objects.filter(status=pending).count(),
            'homilies': cm.Homily.objects.filter(status=pending).count(),
            'photos': cm.Photo.objects.filter(status=pending).count(),
            'downloads': cm.Download.objects.filter(status=pending).count(),
            'faith_questions': cm.FaithQuestion.objects.filter(status=pending).count(),
            'testimonials': Testimonial.objects.filter(status=Testimonial.Status.PENDING).count(),
        },
        'new_requests': requests.count(),
        'intentions_today': PrayerIntention.objects.count(),
    }
    if user_has(request, Role.CURE):
        from accounts.models import User

        data['users'] = User.objects.count()
    return Response(data)

from django.db import transaction
from django.http import Http404, HttpResponse
from django.utils.html import escape
from django.utils import timezone
from rest_framework import mixins, parsers, status, viewsets
from rest_framework.decorators import action, api_view, permission_classes
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.models import Role
from accounts.permissions import IsClergy, IsSecretariat, ReadOnlyOrRole, user_has

from . import models as m
from . import serializers as s
from .agenda_pdf import fold, parse_agenda_pdf
from .site import build_site_payload

PARSERS = [parsers.JSONParser, parsers.MultiPartParser, parsers.FormParser]


class ContentViewSet(viewsets.ModelViewSet):
    """CRUD générique : lecture publique, écriture selon `write_role`.

    Pour les modèles « publiés » (champ `status`) :
    - le public ne voit que le contenu publié ;
    - le secrétariat crée des brouillons ou des propositions « en attente »,
      et ne peut plus modifier un contenu une fois publié ;
    - un prêtre ou le curé publie (valide), dépublie, modifie et supprime.
    """

    permission_classes = [ReadOnlyOrRole]
    parser_classes = PARSERS
    write_role = Role.PRETRE
    delete_role = None
    filter_fields = ()
    search_fields = ()

    @property
    def model(self):
        return self.serializer_class.Meta.model

    @property
    def publishable(self):
        return issubclass(self.model, m.Publishable)

    def get_permissions(self):
        if self.delete_role is None:
            self.delete_role = self.write_role
        return super().get_permissions()

    def is_staff(self):
        return user_has(self.request, Role.SECRETARIAT)

    def is_clergy(self):
        return user_has(self.request, Role.PRETRE)

    def get_queryset(self):
        qs = self.model.objects.all()
        params = self.request.query_params
        if self.publishable:
            if not self.is_staff():
                qs = qs.filter(status=m.Status.PUBLISHED)
            elif params.get('status'):
                qs = qs.filter(status=params['status'])
        for name in self.filter_fields:
            if params.get(name) not in (None, ''):
                qs = qs.filter(**{name: params[name]})
        if params.get('q') and self.search_fields:
            from django.db.models import Q

            query = Q()
            for name in self.search_fields:
                query |= Q(**{f'{name}__icontains': params['q']})
            qs = qs.filter(query)
        return qs

    def _wanted_status(self, default):
        wanted = self.request.data.get('status') or default
        if wanted not in m.Status.values:
            raise ValidationError({'status': 'Statut inconnu.'})
        if wanted == m.Status.PUBLISHED and not self.is_clergy():
            # Le secrétariat propose ; un prêtre valide.
            return m.Status.PENDING
        return wanted

    def perform_create(self, serializer):
        if not self.publishable:
            serializer.save()
            return
        wanted = self._wanted_status(m.Status.PUBLISHED if self.is_clergy() else m.Status.PENDING)
        extra = {'created_by': self.request.user, 'status': wanted}
        if wanted == m.Status.PUBLISHED:
            extra.update(published_by=self.request.user, published_at=timezone.now())
        serializer.save(**extra)

    def perform_update(self, serializer):
        if not self.publishable:
            serializer.save()
            return
        instance = serializer.instance
        if instance.status == m.Status.PUBLISHED and not self.is_clergy():
            raise PermissionDenied('Ce contenu est publié : seul un prêtre ou le curé peut le modifier.')
        extra = {}
        if 'status' in self.request.data:
            wanted = self._wanted_status(instance.status)
            extra['status'] = wanted
            if wanted == m.Status.PUBLISHED and instance.status != m.Status.PUBLISHED:
                extra.update(published_by=self.request.user, published_at=timezone.now())
        serializer.save(**extra)

    def perform_destroy(self, instance):
        if self.publishable and not self.is_clergy():
            if instance.status == m.Status.PUBLISHED or instance.created_by_id != self.request.user.id:
                raise PermissionDenied('Seul un prêtre ou le curé peut supprimer ce contenu.')
        instance.delete()

    @action(detail=True, methods=['post'], permission_classes=[IsClergy])
    def publish(self, request, pk=None):
        if not self.publishable:
            raise ValidationError('Ce type de contenu n’a pas de validation.')
        obj = self.get_object()
        obj.publish(request.user)
        obj.save()
        return Response(self.get_serializer(obj).data)

    @action(detail=True, methods=['post'], permission_classes=[IsClergy])
    def unpublish(self, request, pk=None):
        if not self.publishable:
            raise ValidationError('Ce type de contenu n’a pas de validation.')
        obj = self.get_object()
        obj.status = m.Status.DRAFT
        obj.save()
        return Response(self.get_serializer(obj).data)


def content_viewset(serializer, write_role=Role.PRETRE, delete_role=None, filter_fields=(), search_fields=(), **attrs):
    return type(
        f'{serializer.Meta.model.__name__}ViewSet',
        (ContentViewSet,),
        {
            'serializer_class': serializer,
            'write_role': write_role,
            'delete_role': delete_role,
            'filter_fields': filter_fields,
            'search_fields': search_fields,
            **attrs,
        },
    )


S, P, C = Role.SECRETARIAT, Role.PRETRE, Role.CURE

ProjectViewSet = content_viewset(s.ProjectSerializer, P)
MunusViewSet = content_viewset(s.MunusSerializer, P)
# Les fiches des prêtres (noms, fonctions, lien avec un compte) sont gérées par l'administrateur et le curé.
PriestViewSet = content_viewset(s.PriestSerializer, Role.ADMIN)
MassTimeViewSet = content_viewset(s.MassTimeSerializer, S, filter_fields=('day',))
AppointmentViewSet = content_viewset(s.AppointmentSerializer, S)
SacramentViewSet = content_viewset(s.SacramentSerializer, S)
SectorViewSet = content_viewset(s.SectorSerializer, P)
CevViewSet = content_viewset(s.CevSerializer, S, filter_fields=('sector',), search_fields=('name', 'lead'))
DescentViewSet = content_viewset(s.DescentSerializer, S, filter_fields=('sector',))
PlatformViewSet = content_viewset(s.PlatformSerializer, P)
AssociationViewSet = content_viewset(s.AssociationSerializer, S, filter_fields=('platform', 'is_youth'), search_fields=('name',))
ChoirViewSet = content_viewset(s.ChoirSerializer, S)
CouncilViewSet = content_viewset(s.CouncilSerializer, P)
CommissionViewSet = content_viewset(s.CommissionSerializer, P)
PrayerViewSet = content_viewset(s.PrayerSerializer, P)
FaithQuestionViewSet = content_viewset(s.FaithQuestionSerializer, P, search_fields=('question', 'answer'))
NewsViewSet = content_viewset(s.NewsSerializer, S, filter_fields=('category',), search_fields=('title', 'text'))
EventViewSet = content_viewset(s.EventSerializer, S, filter_fields=('category',), search_fields=('title', 'audience', 'place'))
HomilyViewSet = content_viewset(s.HomilySerializer, P, filter_fields=('kind', 'priest'), search_fields=('title', 'text'))
PhotoViewSet = content_viewset(s.PhotoSerializer, S, filter_fields=('category',))
DownloadViewSet = content_viewset(s.DownloadSerializer, S)
HistoryChapterViewSet = content_viewset(s.HistoryChapterSerializer, P)


class MediaItemViewSet(ContentViewSet):
    """Médias d'un enseignement (prêtres) ou d'une association (secrétariat et au-dessus)."""

    serializer_class = s.MediaItemSerializer
    write_role = S
    filter_fields = ('homily', 'association', 'kind')

    def _check_parent(self, data):
        homily = data.get('homily')
        if homily and not self.is_clergy():
            raise PermissionDenied('Seul un prêtre peut modifier les médias d’un enseignement.')

    def perform_create(self, serializer):
        self._check_parent(serializer.validated_data)
        serializer.save()

    def perform_update(self, serializer):
        self._check_parent({'homily': serializer.validated_data.get('homily', serializer.instance.homily)})
        serializer.save()

    def perform_destroy(self, instance):
        self._check_parent({'homily': instance.homily})
        instance.file.delete(save=False)
        instance.delete()


class DonationAccountViewSet(ContentViewSet):
    """Coordonnées de dons. Lecture publique des comptes actifs ; écriture par le curé seul."""

    serializer_class = s.DonationAccountSerializer
    write_role = C

    def get_queryset(self):
        qs = m.DonationAccount.objects.all()
        return qs if self.is_staff() else qs.filter(active=True)

    def perform_create(self, serializer):
        serializer.save(updated_by=self.request.user)

    def perform_update(self, serializer):
        serializer.save(updated_by=self.request.user)


class ParishSettingsView(APIView):
    """Fiche de la paroisse : lecture publique, modification par le secrétariat et au-dessus."""

    parser_classes = PARSERS

    def get_permissions(self):
        if self.request.method in ('GET', 'HEAD', 'OPTIONS'):
            return [AllowAny()]
        return [IsSecretariat()]

    def get(self, request):
        return Response(s.ParishSettingsSerializer(m.ParishSettings.load(), context={'request': request}).data)

    def patch(self, request):
        serializer = s.ParishSettingsSerializer(
            m.ParishSettings.load(), data=request.data, partial=True, context={'request': request}
        )
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)

    put = patch


@api_view(['GET'])
@permission_classes([AllowAny])
def site_payload(request):
    """Tout le contenu public en une seule requête, au format attendu par le front-end."""
    response = Response(build_site_payload(request))
    response['Cache-Control'] = 'public, max-age=60'
    return response


# --- Import du programme PDF -----------------------------------------------------


def _comparable(title):
    return ''.join(ch for ch in fold(title) if ch.isalnum() or ch == ' ').strip()


def _match_existing(row):
    """Même date et même titre — ou un titre qui prolonge l'autre
    (« Messe à la grotte » ≈ « Messe à la grotte — secteur Saint Marc »)."""
    wanted = _comparable(row['title'])
    if not wanted:
        return None
    partial = None
    for event in m.Event.objects.filter(date=row['date']):
        current = _comparable(event.title)
        if current == wanted:
            return event
        if len(min(current, wanted, key=len)) >= 12 and (current.startswith(wanted) or wanted.startswith(current)):
            partial = partial or event
    return partial


class AgendaImportViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, mixins.CreateModelMixin,
                          mixins.DestroyModelMixin, viewsets.GenericViewSet):
    """Téléverser un programme PDF, relire les lignes détectées, puis les appliquer à l'agenda.

    POST /agenda-imports/            (multipart : file, [year], [auto_apply], [publish])
    POST /agenda-imports/{id}/apply/ (JSON : rows=[...], publish=true|false)
    """

    serializer_class = s.AgendaImportSerializer
    permission_classes = [IsSecretariat]
    parser_classes = PARSERS
    queryset = m.AgendaImport.objects.all()

    def create(self, request, *args, **kwargs):
        upload = request.FILES.get('file')
        if not upload:
            raise ValidationError({'file': 'Choisissez un fichier PDF.'})
        if not upload.name.lower().endswith('.pdf') or upload.size > 15 * 1024 * 1024:
            raise ValidationError({'file': 'Le fichier doit être un PDF de moins de 15 Mo.'})
        year = request.data.get('year')
        try:
            result = parse_agenda_pdf(upload, default_year=int(year) if year else None)
        except Exception:  # PDF illisible, chiffré ou corrompu
            raise ValidationError({'file': 'Impossible de lire ce PDF. Vérifiez qu’il contient du texte (et non une image scannée).'})
        upload.seek(0)

        payload = result.as_dict()
        for row in payload['rows']:
            existing = _match_existing(row)
            row['include'] = True
            row['existing_id'] = existing.id if existing else None
            row['action'] = 'update' if existing else 'create'
            row['similar_title'] = ''
            if not existing:
                # Même(s) date(s) mais titre différent : probablement le même événement formulé autrement.
                similar = m.Event.objects.filter(date=row['date'], date_end=row['date_end']).first()
                if similar:
                    row.update(include=False, action='possible_duplicate', similar_title=similar.title)

        record = m.AgendaImport.objects.create(
            file=upload, original_name=upload.name, uploaded_by=request.user, parsed_rows=payload['rows']
        )
        data = {**self.get_serializer(record).data, 'ignored': payload['ignored'], 'method': payload['method']}
        if str(request.data.get('auto_apply', '')).lower() in {'1', 'true', 'on'}:
            data['applied'] = self._apply(record, payload['rows'], request.data.get('publish'))
            data['applied']['skipped_duplicates'] = sum(1 for r in payload['rows'] if r['action'] == 'possible_duplicate')
        return Response(data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=['post'])
    def apply(self, request, pk=None):
        record = self.get_object()
        rows = request.data.get('rows', record.parsed_rows)
        if not isinstance(rows, list):
            raise ValidationError({'rows': 'Liste de lignes attendue.'})
        return Response(self._apply(record, rows, request.data.get('publish')))

    @transaction.atomic
    def _apply(self, record, rows, publish):
        clergy = user_has(self.request, Role.PRETRE)
        publish = str(publish).lower() in {'1', 'true', 'on'} if publish is not None else clergy
        target_status = m.Status.PUBLISHED if (publish and clergy) else m.Status.PENDING
        created = updated = 0
        errors = []
        for index, row in enumerate(rows):
            if not row.get('include', True):
                continue
            serializer = s.EventSerializer(data={
                'title': row.get('title', ''),
                'date': row.get('date'),
                'date_end': row.get('date_end') or None,
                'time': row.get('time', ''),
                'place': row.get('place', ''),
                'audience': row.get('audience', ''),
                'category': row.get('category') or 'paroisse',
            })
            if not serializer.is_valid():
                errors.append({'index': index, 'errors': serializer.errors})
                continue
            data = serializer.validated_data
            existing = _match_existing({'date': data['date'], 'title': data['title']})
            if existing and existing.status == m.Status.PUBLISHED and not clergy:
                errors.append({'index': index, 'errors': {'detail': 'Événement déjà publié : seul un prêtre peut le modifier.'}})
                continue
            if existing:
                for key, value in data.items():
                    if key == 'title' and len(existing.title) > len(value):
                        continue  # on garde le titre le plus complet
                    if value not in ('', None) or key == 'date_end':
                        setattr(existing, key, value)
                existing.source = record
                if target_status == m.Status.PUBLISHED and existing.status != m.Status.PUBLISHED:
                    existing.publish(self.request.user)
                existing.save()
                updated += 1
            else:
                event = m.Event(**data, source=record, created_by=self.request.user, status=target_status)
                if target_status == m.Status.PUBLISHED:
                    event.publish(self.request.user)
                event.save()
                created += 1
        record.created_count += created
        record.updated_count += updated
        record.applied_at = timezone.now()
        record.save()
        return {'created': created, 'updated': updated, 'errors': errors, 'status': target_status}


SHARE_PAGE = """<!DOCTYPE html>
<html lang="fr"><head><meta charset="utf-8">
<title>{title}</title>
<meta name="description" content="{description}">
<meta property="og:type" content="article">
<meta property="og:site_name" content="{site}">
<meta property="og:title" content="{title}">
<meta property="og:description" content="{description}">
<meta property="og:url" content="{url}">
<meta property="og:image" content="{image}">
<meta name="twitter:card" content="summary_large_image">
<link rel="canonical" href="{url}">
<meta http-equiv="refresh" content="0; url={url}">
</head><body><p><a href="{url}">{title}</a></p></body></html>"""


def share_homily(request, pk):
    """Lien à partager (WhatsApp, Facebook) : aperçu avec titre, résumé et image, puis redirection vers la page."""
    homily = m.Homily.objects.filter(pk=pk, status=m.Status.PUBLISHED, date__lte=timezone.localdate()).first()
    if not homily:
        raise Http404
    parish = m.ParishSettings.load()
    image = homily.cover or parish.hero_image or parish.logo
    kind = 'Enseignement' if homily.kind == 'enseignement' else 'Homélie'
    description = homily.excerpt or homily.text[:200] or f'{kind} — {parish.full_name}'
    html = SHARE_PAGE.format(
        title=escape(f'{homily.title} · {kind}'),
        description=escape(description.replace('\n', ' ').strip()),
        site=escape(parish.full_name),
        url=escape(request.build_absolute_uri(f'/foi/enseignements/{homily.pk}')),
        image=escape(request.build_absolute_uri(image.url)) if image else '',
    )
    return HttpResponse(html)


IMAGE_EXTENSIONS = ('.jpg', '.jpeg', '.png', '.webp')


class ActivityViewSet(mixins.ListModelMixin, mixins.CreateModelMixin, mixins.DestroyModelMixin, viewsets.GenericViewSet):
    """Activités des mouvements, publiées depuis la page « Mon mouvement ».

    Le responsable d'un mouvement envoie un titre, un texte et des photos ; l'activité
    attend la validation d'un prêtre (rubrique Annonces), puis ses photos entrent
    d'elles-mêmes dans la galerie, classées au nom du mouvement.
    """

    permission_classes = [IsAuthenticated]
    parser_classes = [parsers.MultiPartParser, parsers.FormParser]

    def get_queryset(self):
        qs = m.News.objects.filter(association__isnull=False).select_related('association').prefetch_related('photos')
        if user_has(self.request, Role.PRETRE):
            return qs
        return qs.filter(association_id=self.request.user.association_id) if self.request.user.association_id else qs.none()

    def _row(self, news):
        return {'id': news.id, 'title': news.title, 'date': news.date.isoformat(), 'text': news.text,
                'status': news.status, 'status_label': news.get_status_display(), 'association': news.association.name,
                'photos': [self.request.build_absolute_uri(ph.image.url) for ph in news.photos.all()]}

    def list(self, request, *args, **kwargs):
        return Response([self._row(n) for n in self.get_queryset()[:50]])

    def create(self, request, *args, **kwargs):
        association = request.user.association
        if not association:
            raise PermissionDenied('Votre compte n’est relié à aucun mouvement. Demandez-le à l’administrateur.')
        title = (request.data.get('title') or '').strip()[:300]
        text = (request.data.get('text') or '').strip()[:5000]
        images = request.FILES.getlist('images')
        if not title or not text:
            raise ValidationError('Le titre et le texte sont obligatoires.')
        if len(images) > 12 or any(not img.name.lower().endswith(IMAGE_EXTENSIONS) for img in images):
            raise ValidationError('Jusqu’à 12 photos, au format JPG, PNG ou WebP.')
        clergy = user_has(request, Role.PRETRE)
        with transaction.atomic():
            news = m.News.objects.create(
                title=title, text=text, date=request.data.get('date') or timezone.localdate(), category=association.name,
                association=association, created_by=request.user,
                status=m.Status.PUBLISHED if clergy else m.Status.PENDING,
                published_at=timezone.now() if clergy else None,
            )
            for i, img in enumerate(images):
                m.Photo.objects.create(image=img, news=news, caption=title, alt=f'{association.name} — {title}',
                                       category=association.name, order=1000 + i, status=news.status,
                                       created_by=request.user)
        return Response(self._row(news), status=status.HTTP_201_CREATED)

    def perform_destroy(self, instance):
        # Le responsable peut retirer une activité tant qu'elle n'est pas publiée.
        if instance.status == m.Status.PUBLISHED and not user_has(self.request, Role.PRETRE):
            raise PermissionDenied('Une activité publiée ne peut être retirée que par un prêtre.')
        instance.delete()

"""Contenu public agrégé, au format du fichier `src/data/content.js` du front-end.

Une seule requête suffit à afficher tout le site : important pour des fidèles
qui consultent surtout depuis un téléphone, avec une connexion parfois lente.

`?lang=en` renvoie la version anglaise : chaque champ traduit dans l'administration
remplace le français ; un champ non traduit reste en français.
"""
from django.db.models import Q
from django.utils import timezone

from interactions.models import Testimonial

from . import models as m

LANGUAGES = ('fr', 'en')

KIND_LABELS_EN = {
    'mobile_money': 'MTN Mobile Money',
    'orange_money': 'Orange Money',
    'bank': 'Bank account',
    'other': 'Other',
}


def _url(request, field):
    if not field:
        return ''
    url = field.url
    return request.build_absolute_uri(url) if request else url


def get_lang(request):
    lang = (request.query_params.get('lang') if hasattr(request, 'query_params') else None) if request else None
    return lang if lang in LANGUAGES else 'fr'


def build_site_payload(request=None, lang=None):
    lang = lang or get_lang(request)
    T = lambda obj, field: obj.tr(field, lang)  # noqa: E731
    p = m.ParishSettings.load()
    published = m.Status.PUBLISHED
    today = timezone.localdate()

    def media(item):
        return {'id': item.id, 'kind': item.kind, 'src': _url(request, item.file) or item.url, 'url': item.url,
                'caption': T(item, 'caption')}

    appointments = {a.slug: a for a in m.Appointment.objects.all()}

    def appt_dict(a):
        return {'id': a.slug, 'title': T(a, 'title'), 'days': T(a, 'days'), 'hours': T(a, 'hours'),
                'place': T(a, 'place'), 'extra': T(a, 'extra')}

    def appt(slug):
        a = appointments.get(slug)
        return appt_dict(a) if a else {'title': '', 'days': '', 'hours': '', 'place': '', 'extra': ''}

    def mass(item):
        return {'id': item.id, 'time': item.time, 'chapelle': item.chapelle, 'petiteEglise': item.petite_eglise,
                'note': T(item, 'note'), 'weekdays': T(item, 'weekdays')}

    masses = list(m.MassTime.objects.all())
    platforms = list(m.Platform.objects.all())
    associations = list(m.Association.objects.select_related('platform').prefetch_related('media'))
    photos = [
        {'id': ph.id, 'src': _url(request, ph.image), 'alt': T(ph, 'alt'), 'caption': T(ph, 'caption'),
         'category': T(ph, 'category'), 'isHero': ph.is_hero}
        # Les photos d'une activité de mouvement suivent le statut de l'activité.
        for ph in m.Photo.objects.filter(Q(status=published, news__isnull=True) | Q(news__status=published))
    ]
    hero = next((ph for ph in photos if ph['isHero']), photos[0] if photos else None)
    if p.hero_image:
        alt = f'The church of {p.full_name}' if lang == 'en' else f'Église de la {p.full_name}'
        hero = {'id': 0, 'src': _url(request, p.hero_image), 'alt': alt, 'caption': '', 'category': '', 'isHero': True}

    def association(a):
        return {'id': a.id, 'slug': a.slug, 'name': a.name, 'summary': T(a, 'summary'),
                'description': T(a, 'description'), 'charism': T(a, 'charism'), 'mission': T(a, 'mission'),
                'history': T(a, 'history'), 'patronSaint': a.patron_saint, 'meeting': T(a, 'meeting'),
                'leader': a.leader, 'chaplain': a.chaplain, 'photo': _url(request, a.photo), 'isYouth': a.is_youth,
                'platform': a.platform.slug if a.platform else '',
                'platformName': T(a.platform, 'name') if a.platform else '',
                'media': [media(x) for x in a.media.all()]}

    by_platform = {}
    for a in associations:
        by_platform.setdefault(a.platform_id, []).append(a)

    commissions = list(m.Commission.objects.all())

    return {
        'lang': lang,
        'parish': {
            'name': p.name,
            'fullName': p.full_name,
            'place': T(p, 'place'),
            'diocese': T(p, 'diocese'),
            'zone': T(p, 'zone'),
            'landmark': T(p, 'landmark'),
            'phone': p.phone,
            'email': p.email,
            'address': p.address,
            'mapsQuery': p.maps_query,
            'latitude': float(p.latitude) if p.latitude is not None else None,
            'longitude': float(p.longitude) if p.longitude is not None else None,
            'transport': T(p, 'transport'),
            'officeHours': T(p, 'office_hours'),
            'churchOpen': T(p, 'church_open'),
            'facebook': p.facebook,
            'youtube': p.youtube,
            'instagram': p.instagram,
            'tiktok': p.tiktok,
            'whatsappNumber': p.whatsapp_number,
            'worshipPlaces': T(p, 'worship_places') or [],
            'themeDiocesan': T(p, 'theme_diocesan'),
            'themeParish': T(p, 'theme_parish'),
            'slogan': T(p, 'slogan'),
            'yearLabel': T(p, 'year_label'),
            'launchDate': p.launch_date.isoformat() if p.launch_date else '',
            'history': T(p, 'history'),
            'cureWord': T(p, 'cure_word'),
            'weeklyRhythm': T(p, 'weekly_rhythm'),
            'donationsIntro': T(p, 'donations_intro'),
            'logo': _url(request, p.logo),
            'heroImage': _url(request, p.hero_image),
        },
        'history': [
            {'id': x.id, 'period': T(x, 'period'), 'title': T(x, 'title'), 'text': T(x, 'text'),
             'image': _url(request, x.image)}
            for x in m.HistoryChapter.objects.all()
        ],
        'pastoralProgram': {
            'objective': T(p, 'objective'),
            'munera': [{'id': x.slug, 'title': T(x, 'title'), 'items': T(x, 'items') or []} for x in m.Munus.objects.all()],
        },
        'priests': [
            {'id': x.slug, 'title': x.title, 'name': x.name, 'role': T(x, 'role'), 'sector': x.sector,
             'chaplaincy': T(x, 'chaplaincy'), 'bio': T(x, 'bio'), 'writeTo': x.write_to, 'pending': x.pending,
             'photo': _url(request, x.photo)}
            for x in m.Priest.objects.all()
        ],
        'schedules': {
            'sunday': [mass(x) for x in masses if x.day == m.MassTime.Day.SUNDAY],
            'saturday': [mass(x) for x in masses if x.day == m.MassTime.Day.SATURDAY],
            'weekday': [mass(x) for x in masses if x.day == m.MassTime.Day.WEEKDAY],
            'confessions': appt('confessions'),
            'teaching': appt('enseignement'),
            'adoration': appt('adoration'),
            'priestHours': appt('permanence'),
            'appointments': [appt_dict(a) for a in appointments.values()],
        },
        'sacraments': [
            {'id': x.slug, 'title': T(x, 'title'), 'action': T(x, 'action'), 'conditions': T(x, 'conditions'),
             'documents': T(x, 'documents'), 'preparation': T(x, 'preparation'), 'calendar': T(x, 'calendar'),
             'contact': T(x, 'contact')}
            for x in m.Sacrament.objects.all()
        ],
        'cevSectors': [
            {'id': x.slug, 'saint': x.saint, 'chaplain': x.chaplain, 'layLeaders': x.lay_leaders, 'blurb': T(x, 'blurb'),
             'cevs': [{'name': c.name, 'lead': c.lead, 'zone': T(c, 'zone'), 'meeting': T(c, 'meeting'),
                       'contact': c.contact} for c in x.cevs.all()],
             'descents': [{'period': T(d, 'period'), 'activity': T(d, 'activity')} for d in x.descents.all()]}
            for x in m.Sector.objects.prefetch_related('cevs', 'descents')
        ],
        'associationPlatforms': [
            {'id': x.slug, 'name': T(x, 'name'), 'subtitle': T(x, 'subtitle'),
             'items': [a.name for a in by_platform.get(x.id, [])],
             'associations': [association(a) for a in by_platform.get(x.id, [])]}
            for x in platforms
        ],
        'youthGroups': {
            'chaplain': T(p, 'youth_chaplain'),
            'items': [a.name for a in associations if a.is_youth],
            'associations': [association(a) for a in associations if a.is_youth],
        },
        'choirs': {
            'chaplain': T(p, 'choirs_chaplain'),
            'note': T(p, 'choirs_note'),
            'items': [{'name': c.name, 'leader': c.leader, 'masses': T(c, 'masses')} for c in m.Choir.objects.all()],
        },
        'councils': [{'name': T(x, 'name'), 'role': T(x, 'role'), 'members': x.members} for x in m.Council.objects.all()],
        'commissions': [T(x, 'name') for x in commissions if not x.proposed],
        'commissionDetails': [
            {'name': T(x, 'name'), 'note': T(x, 'note'), 'members': x.members} for x in commissions if not x.proposed
        ],
        'proposedCommissions': [{'name': T(x, 'name'), 'note': T(x, 'note')} for x in commissions if x.proposed],
        'gallery': photos,
        'heroPhoto': hero,
        'news': [
            {'slug': str(x.id), 'date': x.date.isoformat(), 'category': T(x, 'category'), 'title': T(x, 'title'),
             'image': _url(request, x.image) or next((_url(request, ph.image) for ph in x.photos.all()), ''),
             'text': T(x, 'text'), 'pinned': x.pinned,
             'association': x.association.slug if x.association else None,
             'photos': [_url(request, ph.image) for ph in x.photos.all()],
             'publishOn': x.publish_on.isoformat() if x.publish_on else None,
             'expiresOn': x.expires_on.isoformat() if x.expires_on else None}
            # Fenêtre d'affichage : à partir de « publish_on », jusqu'à « expires_on » inclus.
            for x in m.News.objects.filter(status=published).select_related('association').prefetch_related('photos')
            .filter(Q(publish_on__isnull=True) | Q(publish_on__lte=today))
            .filter(Q(expires_on__isnull=True) | Q(expires_on__gte=today))[:60]
        ],
        'events': [
            {'id': x.id, 'date': x.date.isoformat(), 'dateEnd': x.date_end.isoformat() if x.date_end else None,
             'title': T(x, 'title'), 'time': T(x, 'time'), 'place': T(x, 'place'), 'audience': T(x, 'audience'),
             'category': x.category, 'description': T(x, 'description'), 'image': _url(request, x.image)}
            for x in m.Event.objects.filter(status=published)
        ],
        'homilies': [
            {'id': x.id, 'kind': x.kind, 'priest': str(x.priest) if x.priest else '', 'date': x.date.isoformat(),
             'title': T(x, 'title'), 'cover': _url(request, x.cover), 'excerpt': T(x, 'excerpt'), 'text': T(x, 'text'),
             'audio': _url(request, x.audio), 'videoUrl': x.video_url,
             'media': [media(item) for item in x.media.all()]}
            # Un enseignement publié à l'avance n'apparaît qu'à sa date.
            for x in m.Homily.objects.filter(status=published, date__lte=today).select_related('priest').prefetch_related('media')[:50]
        ],
        'faithQuestions': [
            {'q': T(x, 'question'), 'a': T(x, 'answer')}
            for x in m.FaithQuestion.objects.filter(status=published).exclude(answer='')
        ],
        'prayers': [{'title': T(x, 'title'), 'body': T(x, 'body')} for x in m.Prayer.objects.all()],
        'testimonials': [
            {'title': x.title, 'text': x.text, 'prenom': x.author_name, 'at': x.created_at.isoformat()}
            for x in Testimonial.objects.filter(status=Testimonial.Status.PUBLISHED)[:30]
        ],
        'downloads': [
            {'title': T(x, 'title'), 'type': T(x, 'type_label'), 'url': _url(request, x.file), 'date': x.date.isoformat()}
            for x in m.Download.objects.filter(status=published)
        ],
        'projects': [{'title': T(x, 'title'), 'progress': x.progress, 'text': T(x, 'text')} for x in m.Project.objects.all()],
        'donationAccounts': [
            {'id': x.id, 'kind': x.kind,
             'kindLabel': KIND_LABELS_EN.get(x.kind) if lang == 'en' else x.get_kind_display(),
             'label': T(x, 'label'), 'accountName': x.account_name, 'number': x.number, 'bankName': x.bank_name,
             'rib': x.rib, 'swift': x.swift, 'details': T(x, 'details')}
            for x in m.DonationAccount.objects.filter(active=True)
        ],
    }

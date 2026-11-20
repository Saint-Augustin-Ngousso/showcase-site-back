"""Contenu public agrégé, au format du fichier `src/data/content.js` du front-end.

Une seule requête suffit à afficher tout le site : important pour des fidèles
qui consultent surtout depuis un téléphone, avec une connexion parfois lente.
"""
from django.db.models import Q
from django.utils import timezone

from interactions.models import Testimonial

from . import models as m


def _url(request, field):
    if not field:
        return ''
    url = field.url
    return request.build_absolute_uri(url) if request else url


def _media(request, item):
    return {'id': item.id, 'kind': item.kind, 'src': _url(request, item.file) or item.url, 'url': item.url,
            'caption': item.caption}


def build_site_payload(request=None):
    p = m.ParishSettings.load()
    published = m.Status.PUBLISHED
    today = timezone.localdate()

    appointments = {a.slug: a for a in m.Appointment.objects.all()}

    def appt(slug):
        a = appointments.get(slug)
        if not a:
            return {'title': '', 'days': '', 'hours': '', 'place': '', 'extra': ''}
        return {'title': a.title, 'days': a.days, 'hours': a.hours, 'place': a.place, 'extra': a.extra}

    def mass(item):
        return {'id': item.id, 'time': item.time, 'chapelle': item.chapelle, 'petiteEglise': item.petite_eglise,
                'note': item.note, 'weekdays': item.weekdays}

    masses = list(m.MassTime.objects.all())
    platforms = list(m.Platform.objects.prefetch_related('associations'))
    associations = list(m.Association.objects.select_related('platform').prefetch_related('media'))
    photos = [
        {'id': ph.id, 'src': _url(request, ph.image), 'alt': ph.alt, 'caption': ph.caption,
         'category': ph.category, 'isHero': ph.is_hero}
        for ph in m.Photo.objects.filter(status=published)
    ]
    hero = next((ph for ph in photos if ph['isHero']), photos[0] if photos else None)
    if p.hero_image:
        hero = {'id': 0, 'src': _url(request, p.hero_image), 'alt': f'Église de la {p.full_name}', 'caption': '',
                'category': '', 'isHero': True}

    def association(a):
        return {'id': a.id, 'slug': a.slug, 'name': a.name, 'summary': a.summary, 'description': a.description,
                'charism': a.charism, 'mission': a.mission, 'history': a.history, 'patronSaint': a.patron_saint,
                'meeting': a.meeting, 'leader': a.leader, 'chaplain': a.chaplain, 'photo': _url(request, a.photo),
                'isYouth': a.is_youth, 'platform': a.platform.slug if a.platform else '',
                'platformName': a.platform.name if a.platform else '',
                'media': [_media(request, x) for x in a.media.all()]}

    by_platform = {}
    for a in associations:
        by_platform.setdefault(a.platform_id, []).append(a)

    return {
        'parish': {
            'name': p.name,
            'fullName': p.full_name,
            'place': p.place,
            'diocese': p.diocese,
            'zone': p.zone,
            'landmark': p.landmark,
            'phone': p.phone,
            'email': p.email,
            'address': p.address,
            'mapsQuery': p.maps_query,
            'latitude': float(p.latitude) if p.latitude is not None else None,
            'longitude': float(p.longitude) if p.longitude is not None else None,
            'transport': p.transport,
            'officeHours': p.office_hours,
            'churchOpen': p.church_open,
            'facebook': p.facebook,
            'youtube': p.youtube,
            'instagram': p.instagram,
            'tiktok': p.tiktok,
            'whatsappNumber': p.whatsapp_number,
            'worshipPlaces': p.worship_places or [],
            'themeDiocesan': p.theme_diocesan,
            'themeParish': p.theme_parish,
            'slogan': p.slogan,
            'yearLabel': p.year_label,
            'launchDate': p.launch_date.isoformat() if p.launch_date else '',
            'history': p.history,
            'cureWord': p.cure_word,
            'donationsIntro': p.donations_intro,
            'logo': _url(request, p.logo),
            'heroImage': _url(request, p.hero_image),
        },
        'pastoralProgram': {
            'objective': p.objective,
            'munera': [{'id': x.slug, 'title': x.title, 'items': x.items or []} for x in m.Munus.objects.all()],
        },
        'priests': [
            {'id': x.slug, 'title': x.title, 'name': x.name, 'role': x.role, 'sector': x.sector,
             'chaplaincy': x.chaplaincy, 'bio': x.bio, 'writeTo': x.write_to, 'pending': x.pending,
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
            'appointments': [
                {'id': a.slug, 'title': a.title, 'days': a.days, 'hours': a.hours, 'place': a.place, 'extra': a.extra}
                for a in appointments.values()
            ],
        },
        'sacraments': [
            {'id': x.slug, 'title': x.title, 'action': x.action, 'conditions': x.conditions, 'documents': x.documents,
             'preparation': x.preparation, 'calendar': x.calendar, 'contact': x.contact}
            for x in m.Sacrament.objects.all()
        ],
        'cevSectors': [
            {'id': x.slug, 'saint': x.saint, 'chaplain': x.chaplain, 'layLeaders': x.lay_leaders, 'blurb': x.blurb,
             'cevs': [{'name': c.name, 'lead': c.lead, 'zone': c.zone, 'meeting': c.meeting, 'contact': c.contact}
                      for c in x.cevs.all()],
             'descents': [{'period': d.period, 'activity': d.activity} for d in x.descents.all()]}
            for x in m.Sector.objects.prefetch_related('cevs', 'descents')
        ],
        'associationPlatforms': [
            {'id': x.slug, 'name': x.name, 'subtitle': x.subtitle,
             'items': [a.name for a in by_platform.get(x.id, [])],
             'associations': [association(a) for a in by_platform.get(x.id, [])]}
            for x in platforms
        ],
        'youthGroups': {
            'chaplain': p.youth_chaplain,
            'items': [a.name for a in associations if a.is_youth],
            'associations': [association(a) for a in associations if a.is_youth],
        },
        'choirs': {
            'chaplain': p.choirs_chaplain,
            'note': p.choirs_note,
            'items': [{'name': c.name, 'leader': c.leader, 'masses': c.masses} for c in m.Choir.objects.all()],
        },
        'councils': [{'name': x.name, 'role': x.role, 'members': x.members} for x in m.Council.objects.all()],
        'commissions': [x.name for x in m.Commission.objects.filter(proposed=False)],
        'commissionDetails': [
            {'name': x.name, 'note': x.note, 'members': x.members} for x in m.Commission.objects.filter(proposed=False)
        ],
        'proposedCommissions': [{'name': x.name, 'note': x.note} for x in m.Commission.objects.filter(proposed=True)],
        'gallery': photos,
        'heroPhoto': hero,
        'news': [
            {'slug': str(x.id), 'date': x.date.isoformat(), 'category': x.category, 'title': x.title,
             'image': _url(request, x.image), 'text': x.text, 'pinned': x.pinned,
             'publishOn': x.publish_on.isoformat() if x.publish_on else None,
             'expiresOn': x.expires_on.isoformat() if x.expires_on else None}
            # Fenêtre d'affichage : à partir de « publish_on », jusqu'à « expires_on » inclus.
            for x in m.News.objects.filter(status=published)
            .filter(Q(publish_on__isnull=True) | Q(publish_on__lte=today))
            .filter(Q(expires_on__isnull=True) | Q(expires_on__gte=today))[:30]
        ],
        'events': [
            {'id': x.id, 'date': x.date.isoformat(), 'dateEnd': x.date_end.isoformat() if x.date_end else None,
             'title': x.title, 'time': x.time, 'place': x.place, 'audience': x.audience, 'category': x.category,
             'description': x.description, 'image': _url(request, x.image)}
            for x in m.Event.objects.filter(status=published)
        ],
        'homilies': [
            {'id': x.id, 'kind': x.kind, 'priest': str(x.priest) if x.priest else '', 'date': x.date.isoformat(),
             'title': x.title, 'cover': _url(request, x.cover), 'excerpt': x.excerpt, 'text': x.text,
             'audio': _url(request, x.audio), 'videoUrl': x.video_url,
             'media': [_media(request, item) for item in x.media.all()]}
            for x in m.Homily.objects.filter(status=published).select_related('priest').prefetch_related('media')[:50]
        ],
        'faithQuestions': [
            {'q': x.question, 'a': x.answer} for x in m.FaithQuestion.objects.filter(status=published).exclude(answer='')
        ],
        'prayers': [{'title': x.title, 'body': x.body} for x in m.Prayer.objects.all()],
        'testimonials': [
            {'title': x.title, 'text': x.text, 'prenom': x.author_name, 'at': x.created_at.isoformat()}
            for x in Testimonial.objects.filter(status=Testimonial.Status.PUBLISHED)[:30]
        ],
        'downloads': [
            {'title': x.title, 'type': x.type_label, 'url': _url(request, x.file), 'date': x.date.isoformat()}
            for x in m.Download.objects.filter(status=published)
        ],
        'projects': [{'title': x.title, 'progress': x.progress, 'text': x.text} for x in m.Project.objects.all()],
        'donationAccounts': [
            {'id': x.id, 'kind': x.kind, 'kindLabel': x.get_kind_display(), 'label': x.label,
             'accountName': x.account_name, 'number': x.number, 'bankName': x.bank_name, 'rib': x.rib,
             'swift': x.swift, 'details': x.details}
            for x in m.DonationAccount.objects.filter(active=True)
        ],
    }

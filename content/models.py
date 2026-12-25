"""Contenu public du site, modifiable depuis l'espace d'administration.

Deux familles de modèles :
- le contenu « structurel » (paroisse, prêtres, horaires, secteurs, mouvements…),
  modifié directement par les rôles autorisés ;
- le contenu « publié » (annonces, événements, homélies, photos…), qui suit un
  circuit de validation : brouillon → en attente → publié.
"""
from django.conf import settings
from django.core.validators import FileExtensionValidator
from django.db import models
from django.utils import timezone
from django.utils.text import slugify

DOCUMENT_EXTENSIONS = ['pdf', 'doc', 'docx', 'xls', 'xlsx', 'ppt', 'pptx', 'odt', 'ods', 'jpg', 'jpeg', 'png', 'txt']
AUDIO_EXTENSIONS = ['mp3', 'm4a', 'aac', 'ogg', 'opus', 'wav']


class Status(models.TextChoices):
    DRAFT = 'draft', 'Brouillon'
    PENDING = 'pending', 'En attente de validation'
    PUBLISHED = 'published', 'Publié'


class Ordered(models.Model):
    order = models.PositiveIntegerField('ordre', default=0)

    class Meta:
        abstract = True
        ordering = ['order', 'id']


class Translatable(models.Model):
    """Traductions du contenu : {"en": {"champ": "texte anglais", …}}.

    Le français reste la langue de référence ; un champ sans traduction
    s'affiche en français dans la version anglaise du site.
    """

    TRANSLATABLE = ()
    i18n = models.JSONField('traductions', default=dict, blank=True)

    class Meta:
        abstract = True

    def tr(self, field, lang):
        if lang and lang != 'fr':
            value = (self.i18n or {}).get(lang, {}).get(field)
            if value not in (None, '', []):
                return value
        return getattr(self, field)


class Publishable(models.Model):
    status = models.CharField('statut', max_length=20, choices=Status.choices, default=Status.DRAFT)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name='+'
    )
    published_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name='+'
    )
    published_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True

    def publish(self, user):
        self.status = Status.PUBLISHED
        self.published_by = user
        self.published_at = timezone.now()


# --- Identité de la paroisse ---------------------------------------------------


class ParishSettings(Translatable):
    """Fiche unique de la paroisse (une seule ligne, pk=1)."""

    TRANSLATABLE = ('place', 'diocese', 'zone', 'worship_places', 'theme_diocesan', 'theme_parish', 'slogan', 'year_label', 'objective', 'history', 'cure_word', 'weekly_rhythm', 'landmark', 'transport', 'office_hours', 'church_open', 'youth_chaplain', 'choirs_chaplain', 'choirs_note', 'donations_intro')
    name = models.CharField('nom court', max_length=200, default='Paroisse Saint Augustin')
    full_name = models.CharField('nom complet', max_length=200, default='Paroisse Saint Augustin de Ngousso')
    place = models.CharField('lieu', max_length=200, default='Ngousso, Yaoundé')
    diocese = models.CharField('diocèse', max_length=200, default='Archidiocèse de Yaoundé')
    zone = models.CharField('zone pastorale', max_length=200, default='Zone pastorale de l’Omnisport')
    worship_places = models.JSONField('lieux de culte', default=list, blank=True)

    theme_diocesan = models.CharField('thème diocésain', max_length=300, blank=True)
    theme_parish = models.CharField('thème paroissial', max_length=300, blank=True)
    slogan = models.CharField(max_length=300, blank=True)
    year_label = models.CharField('année pastorale', max_length=100, blank=True)
    launch_date = models.DateField('lancement de l’année', null=True, blank=True)
    objective = models.TextField('objectif général', blank=True)

    history = models.TextField('historique', blank=True)
    cure_word = models.TextField('mot du curé', blank=True)
    weekly_rhythm = models.JSONField('rendez-vous de la semaine', default=list, blank=True)

    address = models.CharField('adresse', max_length=300, blank=True)
    landmark = models.CharField('repère d’accès', max_length=300, blank=True)
    maps_query = models.CharField('recherche Google Maps', max_length=300, blank=True)
    latitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    longitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    transport = models.TextField('comment venir', blank=True)
    phone = models.CharField('téléphone', max_length=50, blank=True)
    email = models.EmailField('courriel', blank=True)
    office_hours = models.CharField('horaires du secrétariat', max_length=300, blank=True)
    church_open = models.CharField('ouverture de l’église', max_length=300, blank=True)
    whatsapp_number = models.CharField('numéro WhatsApp (format international, sans +)', max_length=30, blank=True)
    facebook = models.URLField(blank=True)
    youtube = models.URLField(blank=True)
    instagram = models.URLField(blank=True)
    tiktok = models.URLField(blank=True)

    youth_chaplain = models.CharField('aumônier des jeunes', max_length=200, blank=True)
    choirs_chaplain = models.CharField('aumônier des chorales', max_length=200, blank=True)
    choirs_note = models.TextField('note sur les chorales', blank=True)
    donations_intro = models.TextField('texte d’introduction des dons', blank=True)

    logo = models.ImageField(upload_to='parish/', blank=True)
    hero_image = models.ImageField('image de fond de l’accueil', upload_to='parish/', blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'fiche de la paroisse'
        verbose_name_plural = 'fiche de la paroisse'

    def __str__(self):
        return self.full_name

    def save(self, *args, **kwargs):
        self.pk = 1
        super().save(*args, **kwargs)

    @classmethod
    def load(cls):
        obj, _ = cls.objects.get_or_create(pk=1)
        return obj


class DonationAccount(Ordered, Translatable):
    """Coordonnées de dons : modifiables uniquement par le curé."""

    TRANSLATABLE = ('label', 'details')
    class Kind(models.TextChoices):
        MOBILE_MONEY = 'mobile_money', 'MTN Mobile Money'
        ORANGE_MONEY = 'orange_money', 'Orange Money'
        BANK = 'bank', 'Compte bancaire'
        OTHER = 'other', 'Autre'

    kind = models.CharField('type', max_length=20, choices=Kind.choices)
    label = models.CharField('intitulé affiché', max_length=200)
    account_name = models.CharField('nom du titulaire', max_length=200, blank=True)
    number = models.CharField('numéro (téléphone ou compte)', max_length=100, blank=True)
    bank_name = models.CharField('banque', max_length=200, blank=True)
    rib = models.CharField('RIB / IBAN', max_length=100, blank=True)
    swift = models.CharField('code SWIFT / BIC', max_length=50, blank=True)
    details = models.TextField('précisions', blank=True)
    active = models.BooleanField('affiché sur le site', default=True)
    updated_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name='+')
    updated_at = models.DateTimeField(auto_now=True)

    class Meta(Ordered.Meta):
        verbose_name = 'compte de dons'

    def __str__(self):
        return self.label


class Project(Ordered, Translatable):
    TRANSLATABLE = ('title', 'text')
    title = models.CharField('titre', max_length=200)
    progress = models.PositiveSmallIntegerField('avancement (%)', default=0)
    text = models.TextField('description', blank=True)

    class Meta(Ordered.Meta):
        verbose_name = 'projet'

    def __str__(self):
        return self.title


class Munus(Ordered, Translatable):
    """Un des trois munera du programme pastoral (Enseigner, Sanctifier, Gouverner)."""

    TRANSLATABLE = ('title', 'items')
    slug = models.SlugField(unique=True)
    title = models.CharField('titre', max_length=100)
    items = models.JSONField('éléments', default=list, blank=True)

    class Meta(Ordered.Meta):
        verbose_name = 'bloc du programme pastoral'
        verbose_name_plural = 'programme pastoral'

    def __str__(self):
        return self.title


# --- Prêtres, horaires, sacrements --------------------------------------------


class Priest(Ordered, Translatable):
    TRANSLATABLE = ('role', 'chaplaincy', 'bio')
    slug = models.SlugField(unique=True)
    title = models.CharField('titre', max_length=50, default='Abbé')
    name = models.CharField('nom', max_length=200)
    role = models.CharField('fonction', max_length=200)
    sector = models.CharField('secteur', max_length=100, blank=True)
    chaplaincy = models.TextField('aumônerie', blank=True)
    bio = models.TextField('présentation', blank=True)
    photo = models.ImageField(upload_to='priests/', blank=True)
    write_to = models.BooleanField('bouton « Écrire »', default=False)
    pending = models.BooleanField('informations à confirmer', default=False)
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name='priest_profile'
    )

    class Meta(Ordered.Meta):
        verbose_name = 'prêtre'

    def __str__(self):
        return f'{self.title} {self.name}'


class MassTime(Ordered, Translatable):
    TRANSLATABLE = ('weekdays', 'note')
    class Day(models.TextChoices):
        SUNDAY = 'dimanche', 'Dimanche'
        SATURDAY = 'samedi', 'Samedi (messe anticipée)'
        WEEKDAY = 'semaine', 'En semaine'

    day = models.CharField('jour', max_length=20, choices=Day.choices, default=Day.SUNDAY)
    weekdays = models.CharField('jours précis (en semaine)', max_length=100, blank=True)
    time = models.CharField('heure', max_length=20)
    chapelle = models.BooleanField('à la chapelle', default=True)
    petite_eglise = models.BooleanField('à la petite église', default=False)
    note = models.CharField('remarque', max_length=200, blank=True)

    class Meta(Ordered.Meta):
        verbose_name = 'horaire de messe'

    def __str__(self):
        return f'{self.get_day_display()} {self.time}'


class Appointment(Ordered, Translatable):
    """Rendez-vous réguliers : confessions, enseignement du mercredi, adoration, permanence…"""

    TRANSLATABLE = ('title', 'days', 'hours', 'place', 'extra')
    slug = models.SlugField(unique=True)
    title = models.CharField('titre', max_length=200)
    days = models.CharField('jours', max_length=200, blank=True)
    hours = models.CharField('heures', max_length=100, blank=True)
    place = models.CharField('lieu', max_length=200, blank=True)
    extra = models.TextField('précisions', blank=True)

    class Meta(Ordered.Meta):
        verbose_name = 'rendez-vous régulier'

    def __str__(self):
        return self.title


class Sacrament(Ordered, Translatable):
    TRANSLATABLE = ('title', 'action', 'conditions', 'documents', 'preparation', 'calendar', 'contact')
    slug = models.SlugField(unique=True)
    title = models.CharField('titre', max_length=100)
    action = models.CharField('libellé du bouton', max_length=200)
    conditions = models.TextField(blank=True)
    documents = models.TextField('pièces à fournir', blank=True)
    preparation = models.TextField(blank=True)
    calendar = models.TextField('calendrier', blank=True)
    contact = models.CharField(max_length=200, blank=True)

    class Meta(Ordered.Meta):
        verbose_name = 'sacrement'

    def __str__(self):
        return self.title


# --- Secteurs et CEV -----------------------------------------------------------


class Sector(Ordered, Translatable):
    TRANSLATABLE = ('blurb',)
    slug = models.SlugField(unique=True)
    saint = models.CharField('nom du secteur', max_length=100)
    chaplain = models.CharField('aumônier', max_length=200, blank=True)
    lay_leaders = models.CharField('responsables laïcs', max_length=300, blank=True)
    blurb = models.TextField('présentation', blank=True)

    class Meta(Ordered.Meta):
        verbose_name = 'secteur'

    def __str__(self):
        return self.saint


class Cev(Ordered, Translatable):
    TRANSLATABLE = ('zone', 'meeting')
    sector = models.ForeignKey(Sector, on_delete=models.CASCADE, related_name='cevs', verbose_name='secteur')
    name = models.CharField('nom', max_length=200)
    lead = models.CharField('responsable(s)', max_length=300, blank=True)
    zone = models.TextField('zone délimitée (rues, repères du quartier)', blank=True)
    meeting = models.CharField('jour et lieu de réunion', max_length=300, blank=True)
    contact = models.CharField('contact (publié avec accord)', max_length=100, blank=True)

    class Meta(Ordered.Meta):
        verbose_name = 'CEV'
        verbose_name_plural = 'CEV'

    def __str__(self):
        return self.name


class Descent(Ordered, Translatable):
    TRANSLATABLE = ('period', 'activity')
    sector = models.ForeignKey(Sector, on_delete=models.CASCADE, related_name='descents', verbose_name='secteur')
    period = models.CharField('période', max_length=200)
    activity = models.TextField('activité')

    class Meta(Ordered.Meta):
        verbose_name = 'descente'

    def __str__(self):
        return f'{self.sector} — {self.period}'


# --- Mouvements, conseils, commissions ----------------------------------------


class Platform(Ordered, Translatable):
    TRANSLATABLE = ('name', 'subtitle')
    slug = models.SlugField(unique=True)
    name = models.CharField('nom', max_length=200)
    subtitle = models.CharField('sous-titre', max_length=200, blank=True)

    class Meta(Ordered.Meta):
        verbose_name = 'plateforme d’associations'

    def __str__(self):
        return self.name


class Association(Ordered, Translatable):
    TRANSLATABLE = ('summary', 'description', 'charism', 'mission', 'history', 'meeting')
    platform = models.ForeignKey(
        Platform, null=True, blank=True, on_delete=models.SET_NULL, related_name='associations', verbose_name='plateforme'
    )
    name = models.CharField('nom', max_length=200)
    slug = models.SlugField('adresse de la page', max_length=220, unique=True, blank=True)
    summary = models.CharField('présentation courte (carte)', max_length=300, blank=True)
    description = models.TextField('présentation', blank=True)
    charism = models.TextField('charisme', blank=True)
    mission = models.TextField('missions', blank=True)
    history = models.TextField('histoire du groupe', blank=True)
    patron_saint = models.CharField('saint patron', max_length=200, blank=True)
    meeting = models.CharField('jour et lieu de réunion', max_length=300, blank=True)
    leader = models.CharField('responsable', max_length=200, blank=True)
    chaplain = models.CharField('aumônier', max_length=200, blank=True)
    photo = models.ImageField('image principale', upload_to='associations/', blank=True)
    is_youth = models.BooleanField('groupe de jeunes', default=False)

    class Meta(Ordered.Meta):
        verbose_name = 'association'

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        if not self.slug:
            base = slugify(self.name)[:200] or 'association'
            slug, n = base, 2
            while Association.objects.filter(slug=slug).exclude(pk=self.pk).exists():
                slug, n = f'{base}-{n}', n + 1
            self.slug = slug
        super().save(*args, **kwargs)


class Choir(Ordered, Translatable):
    TRANSLATABLE = ('masses',)
    name = models.CharField('nom', max_length=200)
    leader = models.CharField('responsable', max_length=200, blank=True)
    masses = models.CharField('messes animées', max_length=300, blank=True)

    class Meta(Ordered.Meta):
        verbose_name = 'chorale'

    def __str__(self):
        return self.name


class Council(Ordered, Translatable):
    TRANSLATABLE = ('name', 'role')
    name = models.CharField('nom', max_length=200)
    role = models.TextField('rôle')
    members = models.TextField('membres du bureau', blank=True)

    class Meta(Ordered.Meta):
        verbose_name = 'conseil'

    def __str__(self):
        return self.name


class Commission(Ordered, Translatable):
    TRANSLATABLE = ('name', 'note')
    name = models.CharField('nom', max_length=200)
    note = models.TextField('précision', blank=True)
    members = models.TextField('membres', blank=True)
    proposed = models.BooleanField('simple proposition au curé', default=False)

    class Meta(Ordered.Meta):
        verbose_name = 'commission'

    def __str__(self):
        return self.name


# --- Foi et prière --------------------------------------------------------------


class Prayer(Ordered, Translatable):
    TRANSLATABLE = ('title', 'body')
    title = models.CharField('titre', max_length=200)
    body = models.TextField('texte')

    class Meta(Ordered.Meta):
        verbose_name = 'prière'

    def __str__(self):
        return self.title


class FaithQuestion(Ordered, Publishable, Translatable):
    """Questions sur la foi. Celles des visiteurs arrivent « en attente » sans réponse."""

    TRANSLATABLE = ('question', 'answer')
    question = models.TextField()
    answer = models.TextField('réponse', blank=True)
    asked_by = models.CharField('prénom du demandeur', max_length=100, blank=True)

    class Meta(Ordered.Meta):
        verbose_name = 'question sur la foi'

    def __str__(self):
        return self.question[:60]


# --- Contenu publié avec validation -------------------------------------------


class News(Publishable, Translatable):
    """Annonce ou actualité (annonces de la semaine comprises)."""

    TRANSLATABLE = ('title', 'category', 'text')
    title = models.CharField('titre', max_length=300)
    date = models.DateField(default=timezone.localdate)
    category = models.CharField('catégorie', max_length=100, blank=True)
    text = models.TextField('texte')
    image = models.ImageField('photo', upload_to='news/', blank=True)
    pinned = models.BooleanField('épinglée', default=False)
    publish_on = models.DateField('afficher à partir du', null=True, blank=True)
    expires_on = models.DateField('afficher jusqu’au', null=True, blank=True)
    # Activité publiée par le responsable d'un mouvement : ses photos vont dans la galerie.
    association = models.ForeignKey(
        'Association', null=True, blank=True, on_delete=models.SET_NULL, related_name='activities', verbose_name='mouvement'
    )

    class Meta:
        verbose_name = 'annonce'
        ordering = ['-pinned', '-date', '-id']

    def __str__(self):
        return self.title

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
        # Les photos d'une activité suivent sa validation (galerie).
        self.photos.exclude(status=self.status).update(status=self.status)


class AgendaImport(models.Model):
    """Trace d'un programme PDF téléversé et des événements qu'il a créés."""

    file = models.FileField(upload_to='agenda-imports/', validators=[FileExtensionValidator(['pdf'])])
    original_name = models.CharField(max_length=300, blank=True)
    uploaded_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name='+')
    created_at = models.DateTimeField(auto_now_add=True)
    parsed_rows = models.JSONField(default=list, blank=True)
    created_count = models.PositiveIntegerField(default=0)
    updated_count = models.PositiveIntegerField(default=0)
    applied_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return self.original_name or self.file.name


class Event(Publishable, Translatable):
    TRANSLATABLE = ('title', 'time', 'place', 'audience', 'description')
    class Category(models.TextChoices):
        PAROISSE = 'paroisse', 'Paroisse'
        RECOLLECTION = 'recollection', 'Récollection'
        JEUNES = 'jeunes', 'Jeunes'
        SECTEUR = 'secteur', 'Secteur'
        LITURGIE = 'liturgie', 'Liturgie'
        AUTRE = 'autre', 'Autre'

    title = models.CharField('titre', max_length=300)
    date = models.DateField()
    date_end = models.DateField('date de fin', null=True, blank=True)
    time = models.CharField('heure', max_length=50, blank=True)
    place = models.CharField('lieu', max_length=200, blank=True)
    audience = models.CharField('public', max_length=200, blank=True)
    category = models.CharField('catégorie', max_length=20, choices=Category.choices, default=Category.PAROISSE)
    description = models.TextField(blank=True)
    image = models.ImageField('photo', upload_to='events/', blank=True)
    source = models.ForeignKey(AgendaImport, null=True, blank=True, on_delete=models.SET_NULL, related_name='events')

    class Meta:
        verbose_name = 'événement'
        ordering = ['date', 'id']

    def __str__(self):
        return f'{self.date} — {self.title}'


class Homily(Publishable, Translatable):
    TRANSLATABLE = ('title', 'excerpt', 'text')
    priest = models.ForeignKey(Priest, null=True, blank=True, on_delete=models.SET_NULL, verbose_name='prêtre')
    kind = models.CharField(
        'type', max_length=20, choices=[('homelie', 'Homélie'), ('enseignement', 'Enseignement du mercredi')], default='homelie'
    )
    date = models.DateField(default=timezone.localdate)
    title = models.CharField('titre', max_length=300)
    cover = models.ImageField('image principale', upload_to='homilies/covers/', blank=True)
    excerpt = models.TextField('résumé', blank=True)
    text = models.TextField('description / texte', blank=True)
    audio = models.FileField(upload_to='homilies/', blank=True, validators=[FileExtensionValidator(AUDIO_EXTENSIONS)])
    video_url = models.URLField('lien vidéo', blank=True)

    class Meta:
        verbose_name = 'homélie ou enseignement'
        verbose_name_plural = 'homélies et enseignements'
        ordering = ['-date', '-id']

    def __str__(self):
        return self.title


class Photo(Ordered, Publishable, Translatable):
    TRANSLATABLE = ('alt', 'caption', 'category')
    image = models.ImageField(upload_to='gallery/')
    alt = models.CharField('description de l’image', max_length=300, blank=True)
    caption = models.CharField('légende', max_length=300, blank=True)
    category = models.CharField('catégorie', max_length=100, blank=True)
    is_hero = models.BooleanField('image d’accueil', default=False)
    # Photo d'une activité de mouvement : visible quand l'activité est publiée.
    news = models.ForeignKey(News, null=True, blank=True, on_delete=models.CASCADE, related_name='photos')

    class Meta(Ordered.Meta):
        verbose_name = 'photo'

    def __str__(self):
        return self.caption or self.image.name


class Download(Publishable, Translatable):
    TRANSLATABLE = ('title', 'type_label')
    title = models.CharField('titre', max_length=300)
    file = models.FileField(upload_to='documents/', blank=True, validators=[FileExtensionValidator(DOCUMENT_EXTENSIONS)])
    type_label = models.CharField('type affiché', max_length=100, blank=True)
    date = models.DateField(default=timezone.localdate)

    class Meta:
        verbose_name = 'document'
        ordering = ['-date', '-id']

    def __str__(self):
        return self.title


IMAGE_EXTENSIONS = ['jpg', 'jpeg', 'png', 'webp', 'gif']


class MediaItem(Ordered, Translatable):
    """Image, vidéo, audio ou PDF rattaché à un enseignement ou à une association."""

    TRANSLATABLE = ('caption',)
    class Kind(models.TextChoices):
        IMAGE = 'image', 'Image'
        VIDEO = 'video', 'Vidéo (lien)'
        AUDIO = 'audio', 'Audio'
        PDF = 'pdf', 'Document PDF'

    homily = models.ForeignKey(Homily, null=True, blank=True, on_delete=models.CASCADE, related_name='media')
    association = models.ForeignKey(Association, null=True, blank=True, on_delete=models.CASCADE, related_name='media')
    kind = models.CharField('type', max_length=10, choices=Kind.choices, default=Kind.IMAGE)
    file = models.FileField(
        'fichier', upload_to='media-items/', blank=True,
        validators=[FileExtensionValidator(IMAGE_EXTENSIONS + AUDIO_EXTENSIONS + ['pdf'])],
    )
    url = models.URLField('lien (vidéo YouTube, Facebook…)', blank=True)
    caption = models.CharField('légende', max_length=300, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta(Ordered.Meta):
        verbose_name = 'média'
        constraints = [
            models.CheckConstraint(
                condition=models.Q(homily__isnull=False) | models.Q(association__isnull=False),
                name='media_rattache',
            ),
        ]

    def __str__(self):
        return self.caption or self.get_kind_display()


class HistoryChapter(Ordered, Translatable):
    """Un bloc de l'histoire de la paroisse (page « La paroisse »)."""

    TRANSLATABLE = ('period', 'title', 'text')
    period = models.CharField('période', max_length=100, blank=True)
    title = models.CharField('titre', max_length=200)
    text = models.TextField('texte')
    image = models.ImageField('image', upload_to='history/', blank=True)

    class Meta(Ordered.Meta):
        verbose_name = 'étape de l’histoire'
        verbose_name_plural = 'histoire de la paroisse'

    def __str__(self):
        return self.title

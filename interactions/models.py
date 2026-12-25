"""Ce que les visiteurs envoient au site : intentions, témoignages, demandes."""
from django.conf import settings
from django.db import models


class PrayerIntention(models.Model):
    """Intention de prière.

    Une intention « publique » s'affiche aussitôt sur le mur de prière ; les prêtres
    et le curé peuvent la masquer ou la supprimer. Une intention « privée » n'est
    lue que par l'équipe pastorale.
    """

    class Category(models.TextChoices):
        SANTE = 'sante', 'Santé'
        FAMILLE = 'famille', 'Famille'
        TRAVAIL = 'travail', 'Travail'
        ETUDES = 'etudes', 'Études'
        DEUIL = 'deuil', 'Deuil'
        CONVERSION = 'conversion', 'Conversion'
        ACTION_DE_GRACE = 'action_de_grace', 'Action de grâce'
        AUTRE = 'autre', 'Autre'

    author_name = models.CharField('prénom', max_length=100, blank=True)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name='+')
    category = models.CharField('catégorie', max_length=30, choices=Category.choices, default=Category.AUTRE)
    text = models.TextField('intention')
    is_public = models.BooleanField('affichée sur le mur de prière', default=False)
    hidden = models.BooleanField('masquée par un prêtre', default=False)
    prayed_count = models.PositiveIntegerField('« Je prie aussi »', default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'intention de prière'
        ordering = ['-created_at']

    def __str__(self):
        return self.text[:60]


class Testimonial(models.Model):
    class Status(models.TextChoices):
        PENDING = 'pending', 'En attente'
        PUBLISHED = 'published', 'Publié'

    author_name = models.CharField('prénom', max_length=100)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name='+')
    title = models.CharField('titre', max_length=200)
    text = models.TextField('témoignage')
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PENDING)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'témoignage'
        ordering = ['-created_at']

    def __str__(self):
        return self.title


class ContactRequest(models.Model):
    """Demande envoyée depuis un formulaire : secrétariat, sacrement, prêtre, bénévolat, sujet d’enseignement."""

    class Kind(models.TextChoices):
        SECRETARIAT = 'secretariat', 'Message au secrétariat'
        SACREMENT = 'sacrement', 'Demande de sacrement'
        PRETRE = 'pretre', 'Parler à un prêtre'
        BENEVOLAT = 'benevolat', 'Rejoindre un mouvement'
        ENSEIGNEMENT = 'enseignement', 'Demande d’enseignement'

    class State(models.TextChoices):
        NEW = 'new', 'Nouvelle'
        IN_PROGRESS = 'in_progress', 'En cours'
        DONE = 'done', 'Traitée'

    kind = models.CharField('type', max_length=20, choices=Kind.choices)
    name = models.CharField('prénom', max_length=150)
    contact = models.CharField('contact', max_length=200, blank=True)
    subject = models.CharField('objet', max_length=200, blank=True)
    message = models.TextField()
    extra = models.JSONField(default=dict, blank=True)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name='+')
    state = models.CharField('état', max_length=20, choices=State.choices, default=State.NEW)
    internal_note = models.TextField('note interne', blank=True)
    handled_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name='+')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'demande reçue'
        verbose_name_plural = 'demandes reçues'
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.get_kind_display()} — {self.name}'

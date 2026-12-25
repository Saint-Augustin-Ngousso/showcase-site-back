from django.contrib.auth.models import AbstractUser
from django.db import models


class Role(models.TextChoices):
    """Rôles du site, du moins au plus étendu.

    - paroissien : rôle par défaut à la première connexion Google. Peut confier
      des intentions de prière et des témoignages signés de son nom.
    - secretariat : gère les informations pratiques (contacts, horaires,
      sacrements, CEV, documents), lit les demandes reçues, propose des annonces
      et des événements qui attendent la validation d'un prêtre.
    - pretre : publie, valide, modifie et supprime tout le contenu éditorial,
      importe le programme PDF, modère les intentions de prière.
    - admin : tout ce que fait un prêtre, plus la gestion des utilisateurs et de
      leurs rôles, et les coordonnées de dons (comptes bancaires, Mobile Money).
    - cure : les mêmes droits que l'administrateur. Par respect pour la charge,
      une seule personne peut porter ce rôle (contrainte en base).
    """

    PAROISSIEN = 'paroissien', 'Paroissien'
    SECRETARIAT = 'secretariat', 'Secrétariat'
    PRETRE = 'pretre', 'Prêtre'
    ADMIN = 'admin', 'Administrateur'
    CURE = 'cure', 'Curé'


# Administrateur et curé ont exactement les mêmes droits (rang 3).
ROLE_RANK = {Role.PAROISSIEN: 0, Role.SECRETARIAT: 1, Role.PRETRE: 2, Role.ADMIN: 3, Role.CURE: 3}


class User(AbstractUser):
    email = models.EmailField('adresse e-mail', unique=True)
    role = models.CharField(max_length=20, choices=Role.choices, default=Role.PAROISSIEN)
    google_sub = models.CharField(max_length=255, unique=True, null=True, blank=True)
    avatar_url = models.URLField(max_length=500, blank=True)
    # Responsable d'un mouvement : peut proposer les activités de ce mouvement (page « Mon mouvement »).
    association = models.ForeignKey(
        'content.Association', null=True, blank=True, on_delete=models.SET_NULL, related_name='responsables',
        verbose_name='mouvement dont il est responsable',
    )

    class Meta:
        verbose_name = 'utilisateur'
        ordering = ['-date_joined']
        constraints = [
            models.UniqueConstraint(fields=['role'], condition=models.Q(role='cure'), name='un_seul_cure'),
        ]

    def __str__(self):
        return self.get_full_name() or self.email

    @property
    def display_name(self):
        return self.get_full_name() or self.email.split('@')[0]

    def has_role(self, minimum):
        """Vrai si l'utilisateur a au moins le rôle `minimum`.

        Un superutilisateur Django est traité comme le curé.
        """
        if not self.is_active:
            return False
        if self.is_superuser:
            return True
        return ROLE_RANK.get(self.role, 0) >= ROLE_RANK[minimum]

    @property
    def is_staff_member(self):
        return self.has_role(Role.SECRETARIAT)

    @property
    def is_clergy(self):
        return self.has_role(Role.PRETRE)

    @property
    def is_direction(self):
        """Administrateur ou curé : utilisateurs, rôles, comptes de dons."""
        return self.has_role(Role.ADMIN)

    @property
    def is_cure(self):  # compatibilité : droits de direction
        return self.is_direction

    @property
    def effective_role(self):
        if self.is_superuser and self.role != Role.CURE:
            return Role.ADMIN
        return self.role

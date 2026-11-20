"""Attribue un rôle à un utilisateur : python manage.py set_role email@gmail.com cure"""
from django.core.management.base import BaseCommand, CommandError

from accounts.models import Role, User


class Command(BaseCommand):
    help = 'Attribue un rôle (paroissien, secretariat, pretre, admin, cure) à un utilisateur, créé au besoin.'

    def add_arguments(self, parser):
        parser.add_argument('email')
        parser.add_argument('role', choices=Role.values)

    def handle(self, email, role, **options):
        email = email.strip().lower()
        if '@' not in email:
            raise CommandError('Adresse e-mail invalide.')
        user, created = User.objects.get_or_create(email=email, defaults={'username': email})
        if created:
            user.set_unusable_password()
        if role == Role.CURE and User.objects.filter(role=Role.CURE).exclude(pk=user.pk).exists():
            raise CommandError('La paroisse a déjà un curé. Changez d’abord son rôle.')
        user.role = role
        user.save()
        self.stdout.write(self.style.SUCCESS(f'{email} → {Role(role).label}' + (' (compte créé)' if created else '')))

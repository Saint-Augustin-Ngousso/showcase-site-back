"""Valeurs par défaut à garantir à chaque déploiement, sans écraser ce que l'équipe a saisi.

    python manage.py ensure_defaults --photos-dir /srv/paroisse/seed/photos
"""
from pathlib import Path

from django.core.files import File
from django.core.management.base import BaseCommand

from content.models import ParishSettings

HERO_FILENAME = 'eglise-saint-augustin.jpg'


class Command(BaseCommand):
    help = "Image de fond de l'accueil (photo de l'église) si aucune n'a été choisie."

    def add_arguments(self, parser):
        parser.add_argument('--photos-dir', required=True)

    def handle(self, *args, photos_dir, **options):
        settings = ParishSettings.load()
        source = Path(photos_dir) / HERO_FILENAME
        if not settings.hero_image and source.exists():
            with source.open('rb') as fh:
                settings.hero_image.save(HERO_FILENAME, File(fh), save=True)
            self.stdout.write(self.style.SUCCESS("Image de fond de l'accueil : photo de l'église."))

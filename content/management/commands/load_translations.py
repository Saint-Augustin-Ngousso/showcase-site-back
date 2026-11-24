"""Remplit la version anglaise du contenu initial, sans écraser une traduction existante.

    python manage.py load_translations
"""
from django.apps import apps
from django.core.management.base import BaseCommand

from content.models import Translatable
from content.translations_en import EN


def _lookup(text):
    text = text.strip()
    return EN.get(text) or EN.get(text.replace("'", '’'))


def translate(value):
    if isinstance(value, str):
        return _lookup(value)
    if isinstance(value, list) and value and all(isinstance(v, str) for v in value):
        out = [_lookup(v) for v in value]
        return out if all(out) else None
    return None


class Command(BaseCommand):
    help = 'Complète les traductions anglaises du contenu initial (sans rien écraser).'

    def handle(self, *args, **options):
        filled = 0
        for model in apps.get_app_config('content').get_models():
            if not issubclass(model, Translatable):
                continue
            for obj in model.objects.all():
                i18n = dict(obj.i18n or {})
                en = dict(i18n.get('en') or {})
                changed = False
                for field in model.TRANSLATABLE:
                    if en.get(field):
                        continue
                    value = translate(getattr(obj, field))
                    if value:
                        en[field] = value
                        changed = True
                        filled += 1
                if changed:
                    i18n['en'] = en
                    model.objects.filter(pk=obj.pk).update(i18n=i18n)
        self.stdout.write(self.style.SUCCESS(f'Traductions anglaises ajoutées : {filled} champ(s).'))

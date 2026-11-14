"""Administration technique Django (/django-admin/), en secours de l'espace d'administration du site."""
from django.apps import apps
from django.contrib import admin

for model in apps.get_app_config('content').get_models():
    fields = [f.name for f in model._meta.fields][:6]
    admin.site.register(model, type(f'{model.__name__}Admin', (admin.ModelAdmin,), {'list_display': fields}))

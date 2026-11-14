from django.apps import apps
from django.contrib import admin

for model in apps.get_app_config('interactions').get_models():
    fields = [f.name for f in model._meta.fields][:6]
    admin.site.register(model, type(f'{model.__name__}Admin', (admin.ModelAdmin,), {'list_display': fields}))

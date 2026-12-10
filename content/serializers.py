import json

from rest_framework import serializers

from . import models as m

WORKFLOW_FIELDS = ['status', 'created_by', 'published_by', 'published_at', 'created_at', 'updated_at']


class FlexibleJSONField(serializers.JSONField):
    """Accepte une liste/objet JSON, ou la même chose encodée en texte (formulaires multipart)."""

    def to_internal_value(self, data):
        if isinstance(data, (str, bytes)):
            try:
                data = json.loads(data)
            except ValueError:
                raise serializers.ValidationError('JSON invalide.')
        return super().to_internal_value(data)


class BaseContentSerializer(serializers.ModelSerializer):
    """Sérialiseur de base pour l'espace d'administration.

    - les chaînes vides deviennent `null` pour les champs qui l'acceptent
      (dates, clés étrangères envoyées par formulaire) ;
    - `<champ>__clear=true` vide un champ fichier ou image ;
    - les champs du circuit de validation sont en lecture seule (gérés par la vue).
    """

    created_by_name = serializers.SerializerMethodField()
    published_by_name = serializers.SerializerMethodField()

    def build_standard_field(self, field_name, model_field):
        from django.db.models import JSONField

        field_class, field_kwargs = super().build_standard_field(field_name, model_field)
        if isinstance(model_field, JSONField):
            field_class = FlexibleJSONField
        return field_class, field_kwargs

    def get_fields(self):
        fields = super().get_fields()
        model_fields = {f.name for f in self.Meta.model._meta.get_fields()}
        if 'created_by' not in model_fields:
            fields.pop('created_by_name', None)
            fields.pop('published_by_name', None)
        return fields

    def get_created_by_name(self, obj):
        user = getattr(obj, 'created_by', None)
        return user.display_name if user else ''

    def get_published_by_name(self, obj):
        user = getattr(obj, 'published_by', None)
        return user.display_name if user else ''

    def validate_i18n(self, value):
        """Traductions : {"en": {"champ_traduisible": "texte" | ["liste", …]}} uniquement."""
        allowed = set(getattr(self.Meta.model, 'TRANSLATABLE', ()))
        if not isinstance(value, dict):
            raise serializers.ValidationError('Format de traduction invalide.')
        clean = {}
        for lang, fields in value.items():
            if lang not in ('en',) or not isinstance(fields, dict):
                raise serializers.ValidationError(f'Langue non prise en charge : {lang}.')
            clean[lang] = {}
            for field, text in fields.items():
                if field not in allowed:
                    continue
                if isinstance(text, list):
                    text = [str(t).strip() for t in text if str(t).strip()]
                elif text is None:
                    text = ''
                elif not isinstance(text, str):
                    raise serializers.ValidationError(f'Traduction invalide pour « {field} ».')
                if text:
                    clean[lang][field] = text
        return clean

    def to_internal_value(self, data):
        # Copie superficielle : un QueryDict.copy() ferait un deepcopy des fichiers envoyés.
        if hasattr(data, 'getlist'):
            data = {key: data.get(key) for key in data.keys()}
        else:
            data = dict(data)
        clears = []
        for name, field in self.fields.items():
            if field.read_only or name not in data:
                continue
            if isinstance(field, serializers.FileField):
                value = data.get(name)
                if value in ('', None, 'null'):
                    data.pop(name)
                continue
            if data.get(name) == '' and getattr(field, 'allow_null', False):
                data[name] = None
        for key in list(data.keys()):
            if key.endswith('__clear') and str(data.get(key)).lower() in {'1', 'true', 'on'}:
                clears.append(key[: -len('__clear')])
        validated = super().to_internal_value(data)
        for name in clears:
            if name in self.fields and isinstance(self.fields[name], serializers.FileField):
                validated[name] = None
        return validated

    def update(self, instance, validated_data):
        for name, value in list(validated_data.items()):
            if value is None and isinstance(self.fields.get(name), serializers.FileField):
                getattr(instance, name).delete(save=False)
                validated_data[name] = ''
        return super().update(instance, validated_data)


def build_serializer(model, exclude=(), extra_read_only=(), base=BaseContentSerializer, **attrs):
    read_only = [f for f in WORKFLOW_FIELDS if f in {fld.name for fld in model._meta.get_fields()}]
    meta = type('Meta', (), {
        'model': model,
        'exclude': list(exclude) or None,
        'read_only_fields': read_only + list(extra_read_only),
    })
    if not exclude:
        meta.fields = '__all__'
        del meta.exclude
    return type(f'{model.__name__}Serializer', (base,), {'Meta': meta, **attrs})


ParishSettingsSerializer = build_serializer(m.ParishSettings, extra_read_only=['id'])
DonationAccountSerializer = build_serializer(m.DonationAccount, extra_read_only=['updated_by', 'updated_at'])
ProjectSerializer = build_serializer(m.Project)
MunusSerializer = build_serializer(m.Munus)
MassTimeSerializer = build_serializer(m.MassTime)
AppointmentSerializer = build_serializer(m.Appointment)
SacramentSerializer = build_serializer(m.Sacrament)
CevSerializer = build_serializer(m.Cev)
DescentSerializer = build_serializer(m.Descent)
PlatformSerializer = build_serializer(m.Platform)
ChoirSerializer = build_serializer(m.Choir)
CouncilSerializer = build_serializer(m.Council)
CommissionSerializer = build_serializer(m.Commission)
PrayerSerializer = build_serializer(m.Prayer)
FaithQuestionSerializer = build_serializer(m.FaithQuestion)
NewsSerializer = build_serializer(m.News)
PhotoSerializer = build_serializer(m.Photo)
DownloadSerializer = build_serializer(m.Download)
HistoryChapterSerializer = build_serializer(m.HistoryChapter)


class PriestSerializer(build_serializer(m.Priest, extra_read_only=['user'])):
    # Le lien fiche ↔ compte se fait uniquement depuis « Utilisateurs et rôles ».
    user_email = serializers.EmailField(source='user.email', read_only=True, default='')


class SectorSerializer(build_serializer(m.Sector)):
    cev_count = serializers.IntegerField(source='cevs.count', read_only=True)


class AssociationSerializer(build_serializer(m.Association)):
    platform_name = serializers.CharField(source='platform.name', read_only=True, default='')
    media_count = serializers.IntegerField(source='media.count', read_only=True)


class HomilySerializer(build_serializer(m.Homily)):
    priest_name = serializers.SerializerMethodField()
    media_count = serializers.IntegerField(source='media.count', read_only=True)

    def get_priest_name(self, obj):
        return str(obj.priest) if obj.priest else ''


class EventSerializer(build_serializer(m.Event, extra_read_only=['source'])):
    def validate(self, attrs):
        start = attrs.get('date', getattr(self.instance, 'date', None))
        end = attrs.get('date_end', getattr(self.instance, 'date_end', None))
        if start and end and end < start:
            raise serializers.ValidationError({'date_end': 'La date de fin précède la date de début.'})
        return attrs


class AgendaImportSerializer(serializers.ModelSerializer):
    uploaded_by_name = serializers.SerializerMethodField()

    class Meta:
        model = m.AgendaImport
        fields = ['id', 'file', 'original_name', 'uploaded_by_name', 'created_at', 'parsed_rows',
                  'created_count', 'updated_count', 'applied_at']
        read_only_fields = fields

    def get_uploaded_by_name(self, obj):
        return obj.uploaded_by.display_name if obj.uploaded_by else ''


class MediaItemSerializer(BaseContentSerializer):
    class Meta:
        model = m.MediaItem
        fields = ['id', 'homily', 'association', 'kind', 'file', 'url', 'caption', 'order', 'created_at']
        read_only_fields = ['created_at']

    def validate(self, attrs):
        get = lambda name: attrs.get(name, getattr(self.instance, name, None))  # noqa: E731
        if bool(get('homily')) == bool(get('association')):
            raise serializers.ValidationError('Le média doit être rattaché à un enseignement ou à une association.')
        kind = get('kind')
        if kind == m.MediaItem.Kind.VIDEO and not get('url'):
            raise serializers.ValidationError({'url': 'Indiquez le lien de la vidéo.'})
        if kind == m.MediaItem.Kind.PDF and not get('file'):
            raise serializers.ValidationError({'file': 'Choisissez un fichier PDF.'})
        if kind in (m.MediaItem.Kind.IMAGE, m.MediaItem.Kind.AUDIO) and not get('file') and not get('url'):
            raise serializers.ValidationError({'file': 'Choisissez un fichier.'})
        upload = attrs.get('file')
        if upload and hasattr(upload, 'name'):
            ext = upload.name.rsplit('.', 1)[-1].lower()
            if kind == m.MediaItem.Kind.IMAGE and ext not in m.IMAGE_EXTENSIONS:
                raise serializers.ValidationError({'file': 'Image attendue (jpg, png, webp).'})
            if kind == m.MediaItem.Kind.AUDIO and ext not in m.AUDIO_EXTENSIONS:
                raise serializers.ValidationError({'file': 'Fichier audio attendu (mp3, m4a, ogg…).'})
            if kind == m.MediaItem.Kind.PDF and ext != 'pdf':
                raise serializers.ValidationError({'file': 'Fichier PDF attendu.'})
            if ext == 'pdf' and kind != m.MediaItem.Kind.PDF:
                raise serializers.ValidationError({'file': 'Un PDF doit être ajouté comme « Document PDF ».'})
        return attrs

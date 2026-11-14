from rest_framework import serializers

from .models import ContactRequest, PrayerIntention, Testimonial

MAX_TEXT = 3000


class HoneypotMixin(serializers.Serializer):
    """Champ invisible « website » : rempli = robot, la demande est refusée."""

    website = serializers.CharField(required=False, allow_blank=True, write_only=True)

    def validate_website(self, value):
        if value:
            raise serializers.ValidationError('Envoi refusé.')
        return value

    def create(self, validated_data):
        validated_data.pop('website', None)
        return super().create(validated_data)


class PublicIntentionSerializer(serializers.ModelSerializer):
    category_label = serializers.CharField(source='get_category_display', read_only=True)

    class Meta:
        model = PrayerIntention
        fields = ['id', 'author_name', 'category', 'category_label', 'text', 'prayed_count', 'created_at']
        read_only_fields = fields


class IntentionCreateSerializer(HoneypotMixin, serializers.ModelSerializer):
    class Meta:
        model = PrayerIntention
        fields = ['id', 'author_name', 'category', 'text', 'is_public', 'website']

    def validate_text(self, value):
        value = value.strip()
        if len(value) < 3:
            raise serializers.ValidationError('Intention trop courte.')
        if len(value) > MAX_TEXT:
            raise serializers.ValidationError('Intention trop longue (3000 caractères au plus).')
        return value


class StaffIntentionSerializer(serializers.ModelSerializer):
    category_label = serializers.CharField(source='get_category_display', read_only=True)
    user_email = serializers.EmailField(source='user.email', read_only=True, default='')

    class Meta:
        model = PrayerIntention
        fields = ['id', 'author_name', 'user_email', 'category', 'category_label', 'text', 'is_public', 'hidden',
                  'prayed_count', 'created_at']
        read_only_fields = ['id', 'author_name', 'user_email', 'category', 'text', 'prayed_count', 'created_at']


class TestimonialCreateSerializer(HoneypotMixin, serializers.ModelSerializer):
    class Meta:
        model = Testimonial
        fields = ['id', 'author_name', 'title', 'text', 'website']


class TestimonialStaffSerializer(serializers.ModelSerializer):
    class Meta:
        model = Testimonial
        fields = ['id', 'author_name', 'title', 'text', 'status', 'created_at']
        read_only_fields = ['id', 'created_at']


class ContactRequestCreateSerializer(HoneypotMixin, serializers.ModelSerializer):
    class Meta:
        model = ContactRequest
        fields = ['id', 'kind', 'name', 'contact', 'subject', 'message', 'extra', 'website']

    def validate_message(self, value):
        if len(value) > MAX_TEXT:
            raise serializers.ValidationError('Message trop long (3000 caractères au plus).')
        return value

    def validate_extra(self, value):
        if not isinstance(value, dict) or len(str(value)) > 2000:
            raise serializers.ValidationError('Données complémentaires invalides.')
        return value


class ContactRequestStaffSerializer(serializers.ModelSerializer):
    kind_label = serializers.CharField(source='get_kind_display', read_only=True)
    handled_by_name = serializers.SerializerMethodField()

    class Meta:
        model = ContactRequest
        fields = ['id', 'kind', 'kind_label', 'name', 'contact', 'subject', 'message', 'extra', 'state',
                  'internal_note', 'handled_by_name', 'created_at', 'updated_at']
        read_only_fields = ['id', 'kind', 'kind_label', 'name', 'contact', 'subject', 'message', 'extra',
                            'handled_by_name', 'created_at', 'updated_at']

    def get_handled_by_name(self, obj):
        return obj.handled_by.display_name if obj.handled_by else ''

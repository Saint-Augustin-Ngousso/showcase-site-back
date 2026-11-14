from rest_framework import serializers

from .models import Role, User


class MeSerializer(serializers.ModelSerializer):
    name = serializers.CharField(source='display_name', read_only=True)
    role = serializers.CharField(source='effective_role', read_only=True)
    role_label = serializers.SerializerMethodField()
    permissions = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = ['id', 'email', 'name', 'first_name', 'last_name', 'avatar_url', 'role', 'role_label', 'permissions']

    def get_role_label(self, obj):
        return Role(obj.effective_role).label

    def get_permissions(self, obj):
        return {
            'staff': obj.is_staff_member,
            'clergy': obj.is_clergy,
            'cure': obj.is_cure,
        }


class UserAdminSerializer(serializers.ModelSerializer):
    """Liste des utilisateurs pour le curé : seul le rôle et l'état actif sont modifiables."""

    name = serializers.CharField(source='display_name', read_only=True)

    class Meta:
        model = User
        fields = ['id', 'email', 'name', 'avatar_url', 'role', 'is_active', 'is_superuser', 'date_joined', 'last_login']
        read_only_fields = ['id', 'email', 'name', 'avatar_url', 'is_superuser', 'date_joined', 'last_login']

    def validate(self, attrs):
        request = self.context['request']
        instance = self.instance
        if instance and instance.pk == request.user.pk:
            if attrs.get('role', instance.role) != Role.CURE and not instance.is_superuser:
                raise serializers.ValidationError('Vous ne pouvez pas retirer votre propre rôle de curé.')
            if attrs.get('is_active') is False:
                raise serializers.ValidationError('Vous ne pouvez pas désactiver votre propre compte.')
        if instance and instance.is_superuser and not request.user.is_superuser:
            raise serializers.ValidationError('Ce compte technique ne peut être modifié que par un administrateur technique.')
        return attrs

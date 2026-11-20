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
            'direction': obj.is_direction,
            'cure': obj.is_direction,
        }


class UserAdminSerializer(serializers.ModelSerializer):
    """Liste des utilisateurs pour le curé : seul le rôle et l'état actif sont modifiables."""

    name = serializers.CharField(source='display_name', read_only=True)

    class Meta:
        model = User
        fields = ['id', 'email', 'name', 'avatar_url', 'role', 'is_active', 'is_superuser', 'date_joined', 'last_login']
        read_only_fields = ['id', 'email', 'name', 'avatar_url', 'is_superuser', 'date_joined', 'last_login']
        # La règle « un seul curé » est vérifiée dans validate(), avec un message lisible.
        validators = []
        extra_kwargs = {'role': {'validators': []}}

    def validate(self, attrs):
        request = self.context['request']
        instance = self.instance
        new_role = attrs.get('role', instance.role if instance else None)
        if new_role == Role.CURE:
            other = User.objects.filter(role=Role.CURE).exclude(pk=getattr(instance, 'pk', None)).first()
            if other:
                raise serializers.ValidationError(
                    f'La paroisse a déjà un curé : {other.display_name}. Changez d’abord son rôle.'
                )
        if instance and instance.pk == request.user.pk:
            if new_role not in (Role.ADMIN, Role.CURE) and not instance.is_superuser:
                raise serializers.ValidationError(
                    'Vous ne pouvez pas retirer vos propres droits d’administration. Demandez à un autre administrateur.'
                )
            if attrs.get('is_active') is False:
                raise serializers.ValidationError('Vous ne pouvez pas désactiver votre propre compte.')
        if instance and instance.is_superuser and not request.user.is_superuser:
            raise serializers.ValidationError('Ce compte technique ne peut être modifié que par un administrateur technique.')
        return attrs

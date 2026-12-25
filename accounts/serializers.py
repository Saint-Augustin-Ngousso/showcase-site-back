from rest_framework import serializers

from content.models import Association, Priest

from .models import Role, User

# Rôles portés par un prêtre : le compte doit être relié à une fiche « prêtre » existante.
PRIEST_ROLES = (Role.PRETRE, Role.CURE)


class MeSerializer(serializers.ModelSerializer):
    name = serializers.CharField(source='display_name', read_only=True)
    role = serializers.CharField(source='effective_role', read_only=True)
    role_label = serializers.SerializerMethodField()
    permissions = serializers.SerializerMethodField()
    association = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = ['id', 'email', 'name', 'first_name', 'last_name', 'avatar_url', 'role', 'role_label', 'permissions',
                  'association']

    def get_association(self, obj):
        a = obj.association
        return {'id': a.id, 'name': a.name, 'slug': a.slug} if a else None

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
    priest = serializers.PrimaryKeyRelatedField(
        source='priest_profile', queryset=Priest.objects.all(), required=False, allow_null=True
    )
    priest_name = serializers.SerializerMethodField()
    association = serializers.PrimaryKeyRelatedField(queryset=Association.objects.all(), required=False, allow_null=True)

    class Meta:
        model = User
        fields = [
            'id', 'email', 'name', 'avatar_url', 'role', 'priest', 'priest_name', 'association',
            'is_active', 'is_superuser', 'date_joined', 'last_login',
        ]
        read_only_fields = ['id', 'email', 'name', 'avatar_url', 'is_superuser', 'date_joined', 'last_login']
        # La règle « un seul curé » est vérifiée dans validate(), avec un message lisible.
        validators = []
        extra_kwargs = {'role': {'validators': []}}

    def get_priest_name(self, obj):
        profile = getattr(obj, 'priest_profile', None)
        return str(profile) if profile else ''

    def validate(self, attrs):
        request = self.context['request']
        instance = self.instance
        new_role = attrs.get('role', instance.role if instance else None)
        if 'priest_profile' in attrs or 'role' in attrs:
            current = getattr(instance, 'priest_profile', None) if instance else None
            priest = attrs.get('priest_profile', current)
            if new_role == Role.PRETRE and priest is None:
                raise serializers.ValidationError(
                    {'priest': 'Choisissez le nom du prêtre (sa fiche) avant de donner le rôle « Prêtre ».'}
                )
            if attrs.get('priest_profile') is not None and new_role not in PRIEST_ROLES:
                raise serializers.ValidationError({'priest': 'Seul un prêtre ou le curé peut être relié à une fiche de prêtre.'})
            if priest is not None and priest.user_id and priest.user_id != getattr(instance, 'pk', None):
                raise serializers.ValidationError(
                    {'priest': f'La fiche « {priest} » est déjà reliée au compte {priest.user.email}.'}
                )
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

    def update(self, instance, validated_data):
        has_priest = 'priest_profile' in validated_data
        priest = validated_data.pop('priest_profile', None)
        instance = super().update(instance, validated_data)
        current = getattr(instance, 'priest_profile', None)
        if instance.role not in PRIEST_ROLES:
            priest, has_priest = None, True  # plus prêtre : on détache la fiche
        if has_priest and current != priest:
            if current:
                current.user = None
                current.save(update_fields=['user'])
            if priest:
                priest.user = instance
                priest.save(update_fields=['user'])
        return User.objects.get(pk=instance.pk)  # relit la fiche reliée

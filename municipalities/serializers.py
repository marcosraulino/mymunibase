from copy import copy

from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import serializers
from rest_framework.settings import api_settings

from .models import Appointment, Municipality, Position, PublicBody, PublicOfficial


class ModelValidationMixin:
    """Run the model validation (``full_clean``) so the API enforces the same rules as the Admin."""

    def validate(self, attrs):
        attrs = super().validate(attrs)
        instance = copy(self.instance) if self.instance else self.Meta.model()
        for field, value in attrs.items():
            setattr(instance, field, value)

        try:
            instance.full_clean()
        except DjangoValidationError as exc:
            errors = exc.message_dict
            if "__all__" in errors:
                errors[api_settings.NON_FIELD_ERRORS_KEY] = errors.pop("__all__")
            raise serializers.ValidationError(errors) from exc

        # Keep the values normalized by the model (for example, extra spaces removed).
        return {field: getattr(instance, field) for field in attrs}


class MunicipalitySerializer(ModelValidationMixin, serializers.ModelSerializer):
    class Meta:
        model = Municipality
        fields = ["id", "name", "state", "ibge_code", "created_at", "updated_at"]


class PublicBodySerializer(ModelValidationMixin, serializers.ModelSerializer):
    class Meta:
        model = PublicBody
        fields = [
            "id",
            "municipality",
            "name",
            "acronym",
            "kind",
            "cnpj",
            "email",
            "phone",
            "street",
            "number",
            "complement",
            "district",
            "postal_code",
            "created_at",
            "updated_at",
        ]
        # CNPJ and CEP may be sent with punctuation; they are stored without it.
        extra_kwargs = {"cnpj": {"max_length": 18}, "postal_code": {"max_length": 9}}


class PositionSerializer(ModelValidationMixin, serializers.ModelSerializer):
    class Meta:
        model = Position
        fields = ["id", "name", "created_at", "updated_at"]


class PublicOfficialSerializer(ModelValidationMixin, serializers.ModelSerializer):
    class Meta:
        model = PublicOfficial
        fields = [
            "id",
            "name",
            "cpf",
            "email",
            "phone",
            "street",
            "number",
            "complement",
            "district",
            "city",
            "state",
            "postal_code",
            "created_at",
            "updated_at",
        ]
        # CPF and CEP may be sent with punctuation; they are stored without it.
        extra_kwargs = {"cpf": {"max_length": 14}, "postal_code": {"max_length": 9}}


class AppointmentSerializer(ModelValidationMixin, serializers.ModelSerializer):
    is_current = serializers.BooleanField(read_only=True)

    class Meta:
        model = Appointment
        fields = [
            "id",
            "public_official",
            "public_body",
            "position",
            "start_date",
            "end_date",
            "is_current",
            "created_at",
            "updated_at",
        ]

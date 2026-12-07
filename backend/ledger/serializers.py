from decimal import Decimal

from rest_framework import serializers

from .models import Transfer


class TransferCreateSerializer(serializers.Serializer):
    recipient_account = serializers.CharField(max_length=24)
    amount = serializers.DecimalField(max_digits=12, decimal_places=2, min_value=Decimal("0.01"))
    narration = serializers.CharField(max_length=140, required=False, allow_blank=True)


class TransferHistorySerializer(serializers.ModelSerializer):
    sender_account = serializers.CharField(source="sender.account_number", read_only=True)
    recipient_account = serializers.CharField(source="recipient.account_number", read_only=True)

    class Meta:
        model = Transfer
        fields = ["id", "reference", "sender_account", "recipient_account", "amount", "currency", "narration", "status", "created_at"]
        read_only_fields = fields

from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from rest_framework import serializers


class RegisterSerializer(serializers.Serializer):
    username = serializers.CharField(max_length=150)
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True, min_length=10, trim_whitespace=False)

    def validate_username(self, value):
        user_model = get_user_model()
        if user_model.objects.filter(username__iexact=value).exists():
            raise serializers.ValidationError("This username is already registered.")
        return value

    def validate_email(self, value):
        user_model = get_user_model()
        if user_model.objects.filter(email__iexact=value).exists():
            raise serializers.ValidationError("This email is already registered.")
        return value

    def validate_password(self, value):
        validate_password(value)
        return value

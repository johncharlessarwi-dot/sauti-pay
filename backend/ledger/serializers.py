from rest_framework import serializers

from .models import Transfer


class TransferCreateSerializer(serializers.Serializer):
    recipient_account = serializers.CharField(max_length=24)
    amount = serializers.DecimalField(max_digits=12, decimal_places=2, min_value=0.01)
    narration = serializers.CharField(max_length=140, required=False, allow_blank=True)


class TransferHistorySerializer(serializers.ModelSerializer):
    sender_account = serializers.CharField(source="sender.account_number", read_only=True)
    recipient_account = serializers.CharField(source="recipient.account_number", read_only=True)

    class Meta:
        model = Transfer
        fields = ["id", "reference", "sender_account", "recipient_account", "amount", "currency", "narration", "status", "created_at"]
        read_only_fields = fields

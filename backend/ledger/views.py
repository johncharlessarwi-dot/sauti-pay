from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import Transfer
from .serializers import TransferCreateSerializer, TransferHistorySerializer
from .services import create_sandbox_transfer


class WalletView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        try:
            account = request.user.wallet
        except Exception:
            return Response({"detail": "Wallet account is not configured."}, status=status.HTTP_404_NOT_FOUND)
        return Response({
            "account_number": account.account_number,
            "balance": str(account.balance),
            "currency": account.currency,
            "status": account.status,
            "mode": "sandbox",
        })


class TransferListCreateView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        try:
            account = request.user.wallet
        except Exception:
            return Response({"detail": "Wallet account is not configured."}, status=status.HTTP_404_NOT_FOUND)
        transfers = Transfer.objects.filter(sender=account) | Transfer.objects.filter(recipient=account)
        return Response(TransferHistorySerializer(transfers.distinct()[:100], many=True).data)

    def post(self, request):
        serializer = TransferCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        key = request.headers.get("Idempotency-Key", "")
        try:
            transfer, created = create_sandbox_transfer(
                sender_id=request.user.wallet.pk,
                recipient_number=serializer.validated_data["recipient_account"],
                amount=serializer.validated_data["amount"],
                idempotency_key=key,
                narration=serializer.validated_data.get("narration", ""),
            )
        except request.user.__class__.DoesNotExist:
            return Response({"detail": "Wallet account is not configured."}, status=status.HTTP_404_NOT_FOUND)
        except DjangoValidationError as exc:
            return Response({"detail": exc.messages}, status=status.HTTP_400_BAD_REQUEST)
        return Response(
            {"transfer": TransferHistorySerializer(transfer).data, "created": created, "mode": "sandbox"},
            status=status.HTTP_201_CREATED if created else status.HTTP_200_OK,
        )

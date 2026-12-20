import csv

from django.core.exceptions import ValidationError as DjangoValidationError
from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models import Q
from django.http import StreamingHttpResponse
import secrets
from rest_framework import status
from rest_framework.authtoken.views import ObtainAuthToken
from rest_framework.authtoken.models import Token
from rest_framework.permissions import AllowAny, IsAdminUser, IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from .models import Account, AuditEvent, Transfer
from .serializers import AuditEventSerializer, RegisterSerializer, TransferCreateSerializer, TransferHistorySerializer
from .services import create_sandbox_transfer


class LoginView(ObtainAuthToken):
    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "login"

    @transaction.atomic
    def post(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.validated_data["user"]
        # Rotate the token on every successful login so a stale token cannot
        # be returned after its 30-day expiry window.
        Token.objects.filter(user=user).delete()
        token = Token.objects.create(user=user)
        AuditEvent.objects.create(
            actor=user,
            event_type=AuditEvent.EventType.LOGIN_SUCCEEDED,
            metadata={"method": "password"},
        )
        return Response({"token": token.key})


class LogoutView(APIView):
    permission_classes = [IsAuthenticated]

    @transaction.atomic
    def post(self, request):
        AuditEvent.objects.create(
            actor=request.user,
            event_type=AuditEvent.EventType.LOGOUT_SUCCEEDED,
            metadata={"method": "token"},
        )
        if request.auth:
            request.auth.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class AuditEventListView(APIView):
    permission_classes = [IsAdminUser]

    def get(self, request):
        try:
            limit = int(request.query_params.get("limit", "100"))
        except (TypeError, ValueError):
            return Response({"detail": "Limit must be an integer between 1 and 200."}, status=status.HTTP_400_BAD_REQUEST)
        if not 1 <= limit <= 200:
            return Response({"detail": "Limit must be an integer between 1 and 200."}, status=status.HTTP_400_BAD_REQUEST)

        events = AuditEvent.objects.select_related("actor", "transfer").order_by("-created_at", "-pk")[:limit]
        return Response(AuditEventSerializer(events, many=True).data)


class WalletView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        try:
            account = request.user.wallet
        except Account.DoesNotExist:
            return Response({"detail": "Wallet account is not configured."}, status=status.HTTP_404_NOT_FOUND)
        return Response({
            "account_number": account.account_number,
            "balance": str(account.balance),
            "currency": account.currency,
            "status": account.status,
            "mode": "sandbox",
        })


def _safe_csv_cell(value):
    """Prevent spreadsheet formula execution from user-controlled text."""
    text_value = "" if value is None else str(value)
    if text_value.lstrip(" \t\r\n").startswith(("=", "+", "-", "@")):
        return "'" + text_value
    return text_value


class _CSVBuffer:
    def write(self, value):
        return value


class WalletStatementExportView(APIView):
    permission_classes = [IsAuthenticated]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "statement_export"

    def get(self, request):
        try:
            account = request.user.wallet
        except Account.DoesNotExist:
            return Response({"detail": "Wallet account is not configured."}, status=status.HTTP_404_NOT_FOUND)

        transfers = (
            Transfer.objects.filter(Q(sender=account) | Q(recipient=account))
            .select_related("sender", "recipient")
            .order_by("-created_at", "-pk")
        )

        def rows():
            writer = csv.writer(_CSVBuffer())
            yield writer.writerow([
                "reference", "created_at", "direction", "counterparty_account",
                "amount", "currency", "status", "narration",
            ])
            for transfer in transfers.iterator(chunk_size=500):
                is_debit = transfer.sender_id == account.pk
                counterparty = transfer.recipient if is_debit else transfer.sender
                yield writer.writerow([
                    _safe_csv_cell(transfer.reference),
                    _safe_csv_cell(transfer.created_at.isoformat()),
                    "debit" if is_debit else "credit",
                    _safe_csv_cell(counterparty.account_number),
                    _safe_csv_cell(transfer.amount),
                    _safe_csv_cell(transfer.currency),
                    _safe_csv_cell(transfer.status),
                    _safe_csv_cell(transfer.narration),
                ])

        response = StreamingHttpResponse(rows(), content_type="text/csv; charset=utf-8")
        response["Content-Disposition"] = 'attachment; filename="sauti-pay-wallet-statement.csv"'
        response["Cache-Control"] = "private, no-store"
        response["X-Content-Type-Options"] = "nosniff"
        return response


class TransferListCreateView(APIView):
    permission_classes = [IsAuthenticated]

    def get_throttles(self):
        # Wallet reads use the normal authenticated-user limit; money-moving
        # sandbox requests receive a stricter, dedicated per-user limit.
        if self.request.method == "POST":
            self.throttle_scope = "transfer_create"
            self.throttle_classes = [ScopedRateThrottle]
        return super().get_throttles()

    def get(self, request):
        try:
            account = request.user.wallet
        except Account.DoesNotExist:
            return Response({"detail": "Wallet account is not configured."}, status=status.HTTP_404_NOT_FOUND)
        transfers = (
            Transfer.objects.filter(sender=account) | Transfer.objects.filter(recipient=account)
        ).select_related("sender", "recipient").order_by("-created_at", "-id")
        return Response(TransferHistorySerializer(transfers.distinct()[:100], many=True).data)

    def post(self, request):
        serializer = TransferCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        key = request.headers.get("Idempotency-Key", "")
        try:
            sender_account = request.user.wallet
            transfer, created = create_sandbox_transfer(
                sender_id=sender_account.pk,
                recipient_number=serializer.validated_data["recipient_account"],
                amount=serializer.validated_data["amount"],
                idempotency_key=key,
                narration=serializer.validated_data.get("narration", ""),
            )
        except Account.DoesNotExist:
            return Response({"detail": "Wallet account is not configured."}, status=status.HTTP_404_NOT_FOUND)
        except DjangoValidationError as exc:
            return Response({"detail": exc.messages}, status=status.HTTP_400_BAD_REQUEST)
        return Response(
            {"transfer": TransferHistorySerializer(transfer).data, "created": created, "mode": "sandbox"},
            status=status.HTTP_201_CREATED if created else status.HTTP_200_OK,
        )


class RegisterView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "registration"

    @transaction.atomic
    def post(self, request):
        serializer = RegisterSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        values = serializer.validated_data
        user_model = get_user_model()
        user = user_model.objects.create_user(
            username=values["username"],
            email=values["email"],
            password=values["password"],
        )
        account = Account.objects.create(
            owner=user,
            account_number="SP" + secrets.token_hex(6).upper(),
            balance="0.00",
        )
        token = Token.objects.create(user=user)
        AuditEvent.objects.create(
            actor=user,
            event_type=AuditEvent.EventType.ACCOUNT_REGISTERED,
            metadata={"wallet_account": account.account_number},
        )
        return Response({
            "token": token.key,
            "user": {"id": user.pk, "username": user.username, "email": user.email},
            "wallet": {
                "account_number": account.account_number,
                "balance": str(account.balance),
                "currency": account.currency,
                "mode": "sandbox",
            },
        }, status=status.HTTP_201_CREATED)

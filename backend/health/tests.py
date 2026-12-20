from unittest.mock import patch

from django.db import OperationalError
from django.test import Client, SimpleTestCase, override_settings
from rest_framework.test import APIRequestFactory

from .views import HealthView


@override_settings(ROOT_URLCONF="health.tests_urls")
class HealthEndpointTests(SimpleTestCase):
    @patch("health.views.connection.ensure_connection")
    def test_health_endpoint_reports_database_readiness(self, ensure_connection):
        request = APIRequestFactory().get("/api/v1/health/")
        response = HealthView.as_view()(request)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["status"], "ok")
        self.assertEqual(response.data["mode"], "sandbox")
        self.assertEqual(response.data["checks"]["database"], "available")
        ensure_connection.assert_called_once()

    @patch("health.views.connection.ensure_connection", side_effect=OperationalError("database unavailable"))
    def test_health_endpoint_returns_503_when_database_is_unavailable(self, ensure_connection):
        request = APIRequestFactory().get("/api/v1/health/")
        response = HealthView.as_view()(request)

        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.data["status"], "degraded")
        self.assertEqual(response.data["checks"]["database"], "unavailable")
        self.assertNotIn("database unavailable", str(response.data))
        ensure_connection.assert_called_once()


@override_settings(CORS_ALLOWED_ORIGINS=["https://frontend.example.test"])
class ApiCorsTests(SimpleTestCase):
    def test_preflight_allows_authorized_idempotent_api_requests(self):
        origin = "https://frontend.example.test"
        response = Client().options(
            "/api/v1/transfers/",
            HTTP_ORIGIN=origin,
            HTTP_ACCESS_CONTROL_REQUEST_METHOD="POST",
            HTTP_ACCESS_CONTROL_REQUEST_HEADERS="authorization,content-type,idempotency-key",
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Access-Control-Allow-Origin"], origin)
        allowed_headers = response["Access-Control-Allow-Headers"].lower()
        self.assertIn("authorization", allowed_headers)
        self.assertIn("content-type", allowed_headers)
        self.assertIn("idempotency-key", allowed_headers)
        self.assertNotIn("Access-Control-Allow-Credentials", response.headers)

    @patch("health.views.connection.ensure_connection")
    def test_unlisted_origin_is_not_granted_cors_access(self, ensure_connection):
        response = Client().get(
            "/api/v1/health/",
            HTTP_ORIGIN="https://untrusted.example.test",
        )

        self.assertNotIn("Access-Control-Allow-Origin", response)
        ensure_connection.assert_called_once()

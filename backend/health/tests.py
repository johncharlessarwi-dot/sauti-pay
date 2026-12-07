from django.test import SimpleTestCase, override_settings
from rest_framework.test import APIRequestFactory
from .views import HealthView


@override_settings(ROOT_URLCONF="health.tests_urls")
class HealthEndpointTests(SimpleTestCase):
    def test_health_endpoint_returns_sandbox_status(self):
        request = APIRequestFactory().get("/api/v1/health/")
        response = HealthView.as_view()(request)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["status"], "ok")
        self.assertEqual(response.data["mode"], "sandbox")

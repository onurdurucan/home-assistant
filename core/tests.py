from django.conf import settings
from django.test import TestCase, override_settings


@override_settings(HA_URL="http://ha.test", HA_TOKEN="top-secret")
class HomeTests(TestCase):
    def get_page(self):
        return self.client.get(
            "/",
            headers={"X-Inertia": "true", "X-Inertia-Version": settings.INERTIA_VERSION},
        )

    def test_renders_home_component(self):
        page = self.get_page().json()
        self.assertEqual(page["component"], "Home")
        self.assertEqual(page["props"]["homeAssistantUrl"], "http://ha.test")
        self.assertIs(page["props"]["tokenConfigured"], True)

    def test_token_is_never_sent_to_the_browser(self):
        self.assertNotContains(self.get_page(), "top-secret")

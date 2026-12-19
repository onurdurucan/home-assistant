from django.conf import settings
from inertia import inertia


@inertia("Home")
def home(request):
    return {
        "homeAssistantUrl": settings.HA_URL,
        "tokenConfigured": bool(settings.HA_TOKEN),
    }

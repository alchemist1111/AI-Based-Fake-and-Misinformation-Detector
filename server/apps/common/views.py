from django.http import JsonResponse


def health(request):
    """Used by Render and Docker to check that the API is running."""
    return JsonResponse({"status": "ok"})
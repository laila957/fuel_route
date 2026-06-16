import json
from django.conf import settings

import requests
from django.http import JsonResponse
from django.views import View
from django.views.decorators.csrf import csrf_exempt
from django.utils.decorators import method_decorator

from .services import plan_trip


@method_decorator(csrf_exempt, name="dispatch")
class TripPlanView(View):

    def post(self, request, *args, **kwargs):
        try:
            body = json.loads(request.body)
        except (json.JSONDecodeError, ValueError):
            return JsonResponse({"error": "Invalid JSON"}, status=400)

        start = (body.get("start") or "").strip()
        finish = (body.get("finish") or "").strip()

        if not start or not finish:
            return JsonResponse({"error": "Both 'start' and 'finish' are required"}, status=400)

        # api_key = os.environ.get("ORS_API_KEY", "")
        api_key = settings.ORS_API_KEY
        if not api_key:
            return JsonResponse({"error": "ORS_API_KEY not set — get a free key at openrouteservice.org"}, status=500)

        try:
            result = plan_trip(start, finish, api_key)
        except ValueError as e:
            return JsonResponse({"error": str(e)}, status=400)
        except requests.HTTPError as e:
            return JsonResponse({"error": f"Routing API error: {e}"}, status=502)
        except Exception as e:
            return JsonResponse({"error": str(e)}, status=500)

        return JsonResponse(result)

    def get(self, request, *args, **kwargs):
        return JsonResponse({
            "endpoint": "POST /api/trip/plan/",
            "body": {"start": "New York, NY", "finish": "Los Angeles, CA"}
        })

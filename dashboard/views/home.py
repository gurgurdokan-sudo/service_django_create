from django.conf import settings
from django.contrib.auth.decorators import login_not_required
from django.http import Http404
from django.shortcuts import get_object_or_404, render

from dashboard.models import Office


@login_not_required
def home(request):
    host = request.get_host().lower()

    office_id = settings.PUBLIC_SITE_OFFICES.get(host)
    if office_id is None:
        raise Http404("公開サイトが見つかりません")

    office = get_object_or_404(Office, pk=office_id)

    public_site_data = {
        "officeInfo": {
            "name": office.name,
            "serviceType": office.get_service_type_code_display(),
            "postalCode": "",
            "address": "",
            "phone": "",
            "businessDays": "",
            "businessHours": "",
            "holidays": "",
            "access": "",
            "mapUrl": "",
            "careManagerNote": "",
        }
    }

    return render(
        request,
        "dashboard/home.html",
        {"public_site_data": public_site_data},
    )
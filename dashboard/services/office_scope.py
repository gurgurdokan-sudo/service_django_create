from django.shortcuts import get_object_or_404

from dashboard.context_processors import get_office
from dashboard.models import UseUser


def scoped_users(request, include_archived=False):
    office = get_office(request)
    if office is None:
        if getattr(request.user, 'is_superuser', False):
            qs = UseUser.objects.all()
            return qs if include_archived else qs.filter(is_archived=False)
        return UseUser.objects.none()
    if include_archived:
        qs = UseUser.objects.filter(office_users__office=office)
    else:
        qs = UseUser.objects.filter(office_users__office=office, office_users__is_archived=False)
    return qs.distinct()


def get_scoped_user_or_404(request, user_id, include_archived=False):
    return get_object_or_404(scoped_users(request, include_archived=include_archived), id=user_id)


def user_in_office(request, user_id):
    return scoped_users(request, include_archived=True).filter(id=user_id).exists()


def scoped_staff(request):
    from django.apps import apps
    Staff = apps.get_model('employees', 'Staff')
    office = get_office(request)
    if office is None:
        return Staff.objects.all() if request.user.is_superuser else Staff.objects.none()
    return Staff.objects.filter(office=office)


def staff_in_office(request, staff_id):
    return scoped_staff(request).filter(pk=staff_id).exists()

def scoped_care_managers(request):
    from dashboard.models import CareManager
    office = get_office(request)
    if office is None:
        return CareManager.objects.all() if request.user.is_superuser else CareManager.objects.none()
    return CareManager.objects.filter(users__in=scoped_users(request)).distinct()

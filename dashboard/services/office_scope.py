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

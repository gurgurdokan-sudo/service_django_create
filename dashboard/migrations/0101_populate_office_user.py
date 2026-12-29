from django.db import migrations


def forwards(apps, schema_editor):
    Office = apps.get_model('dashboard', 'Office')
    UseUser = apps.get_model('dashboard', 'UseUser')
    OfficeUser = apps.get_model('dashboard', 'OfficeUser')
    Record = apps.get_model('dashboard', 'ServiceMonthlyRecord')
    pairs = set(Record.objects.values_list('office_id', 'user_id'))
    archived = dict(UseUser.objects.values_list('id', 'is_archived'))
    for office_id, user_id in pairs:
        if office_id and user_id:
            OfficeUser.objects.get_or_create(office_id=office_id, user_id=user_id, defaults={'is_archived': archived.get(user_id, False)})
    linked = set(OfficeUser.objects.values_list('user_id', flat=True))
    first_office = Office.objects.order_by('id').first()
    if first_office:
        for user in UseUser.objects.exclude(id__in=linked):
            OfficeUser.objects.get_or_create(office=first_office, user=user, defaults={'is_archived': user.is_archived})


class Migration(migrations.Migration):
    dependencies = [('dashboard', '0100_alter_servicemonthlyrecord_unique_together_and_more')]
    operations = [migrations.RunPython(forwards, migrations.RunPython.noop)]

from django.db import migrations

def backfill(apps, schema_editor):
    Entry = apps.get_model('diary', 'Entry')
    Record = apps.get_model('dashboard', 'ServiceMonthlyRecord')
    Office = apps.get_model('dashboard', 'Office')
    first = Office.objects.order_by('id').first()
    matched = fallback = 0
    for entry in Entry.objects.filter(office__isnull=True):
        office_id = None
        if entry.user_id and entry.date:
            rec = Record.objects.filter(user_id=entry.user_id, date__year=entry.date.year, date__month=entry.date.month).order_by('id').first()
            if rec:
                office_id = rec.office_id; matched += 1
        if office_id is None and first:
            office_id = first.id; fallback += 1
        if office_id:
            Entry.objects.filter(pk=entry.pk).update(office_id=office_id)
    print(f'Entry office backfill: matched={matched} fallback={fallback}')

class Migration(migrations.Migration):
    dependencies = [('diary', '0009_entry_office')]
    operations = [migrations.RunPython(backfill, migrations.RunPython.noop)]

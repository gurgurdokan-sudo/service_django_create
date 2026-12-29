from django.core.management.base import BaseCommand
from django.db import transaction

from dashboard.models import ServiceMonthlyRecord


class Command(BaseCommand):
    help = '指定月の未確定レコードにマスタを再適用する'

    def add_arguments(self, parser):
        parser.add_argument('--year', type=int, required=True)
        parser.add_argument('--month', type=int, required=True)
        parser.add_argument('--office-id', type=int, default=None)
        parser.add_argument('--dry-run', action='store_true')

    def handle(self, *args, **options):
        qs = ServiceMonthlyRecord.objects.filter(date__year=options['year'], date__month=options['month']).order_by('id')
        if options['office_id']:
            qs = qs.filter(office_id=options['office_id'])
        totals = {'records': 0, 'skipped': 0, 'plans': 0, 'addons': 0, 'pattern': 0}
        for record in qs:
            if record.confirmed:
                totals['skipped'] += 1
                self.stdout.write(f"record {record.id}: 確定済みのためスキップ")
                continue
            with transaction.atomic():
                counts = record.reapply_master(dry_run=options['dry_run'])
                if options['dry_run']:
                    transaction.set_rollback(True)
            totals['records'] += 1
            for key in ('plans', 'addons', 'pattern'):
                totals[key] += counts.get(key, 0)
            self.stdout.write(f"record {record.id}: {counts}")
        self.stdout.write(f"合計: {totals}" + (' (dry-run)' if options['dry_run'] else ''))

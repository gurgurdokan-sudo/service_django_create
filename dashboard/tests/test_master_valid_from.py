from datetime import date

from django.core.exceptions import ValidationError
from django.test import TestCase

from dashboard.models import AddOnService, OfficeAddOnSetting, ServiceMaster, ServiceMonthlyRecord, ServicePlan
from dashboard.views.addon_csv import import_addon_csv
from .base import BaseTestCase


class MasterValidFromTest(BaseTestCase):
    def setUp(self):
        self.addon = AddOnService.objects.create(service_type_code='78', service_code='6107', type='fixed', unit=100, service_name='処遇改善加算', category='treatment', insurance_type='care', apply_unit='daily')
        self.record = ServiceMonthlyRecord.objects.get(user=self.user1, date=date(2026, 8, 1))
        self.record.addon_pattern=[self.addon.id]; self.record.confirmed=False; self.record.save()
        self.plan = ServicePlan.objects.create(user=self.user1, monthly_record=self.record, year=2026, month=8, service_type_code=78, care_level='要介護1', actual_json={'1': {'main': '1', 'addon': {str(self.addon.id): self.addon.service_name}}})

    def test_for_month_march_old_april_new(self):
        old = ServiceMaster.objects.create(care_level='要介護1', stay_time_category='3-4', service_code='1000', service_name='旧', unit=100, service_type_code=78)
        new = ServiceMaster.objects.create(care_level='要介護1', stay_time_category='3-4', service_code='1000', service_name='新', unit=120, service_type_code=78, valid_from=date(2026, 4, 1))
        self.assertEqual(ServiceMaster.for_month('要介護1', '3-4', 78, 2026, 3).id, old.id)
        self.assertEqual(ServiceMaster.for_month('要介護1', '3-4', 78, 2026, 4).id, new.id)

    def test_snapshot_unchanged_after_master_change(self):
        snap = self.addon.snapshot()
        self.plan.actual_json = {'1': {'main': '1', 'addon': {str(self.addon.id): snap}}}
        self.plan.save()
        before = self.plan.get_addon_summary
        self.addon.unit = 999; self.addon.price = 9999; self.addon.save()
        self.plan.refresh_from_db()
        after = self.plan.get_addon_summary
        key=str(self.addon.id)
        self.assertEqual(before[key]['addon'].unit, after[key]['addon'].unit)
        self.assertEqual(after[key]['addon'].unit, 100)

    def test_reapply_unconfirmed_and_confirmed(self):
        new_addon = AddOnService.objects.create(service_type_code='78', service_code='6107', type='fixed', unit=150, service_name='処遇改善加算', category='treatment', insurance_type='care', apply_unit='daily', valid_from=date(2026, 4, 1))
        counts = self.record.reapply_master()
        self.assertGreaterEqual(counts['plans'], 1)
        self.plan.refresh_from_db()
        values = list(self.plan.actual_json['1']['addon'].values())
        self.assertEqual(values[0]['id'], new_addon.id)
        self.assertEqual(values[0]['unit'], 150)
        self.record.confirmed = True; self.record.save()
        with self.assertRaises(ValueError):
            self.record.reapply_master()

    def test_delete_referenced_and_unreferenced(self):
        with self.assertRaises(ValidationError):
            self.addon.delete()
        free = AddOnService.objects.create(service_type_code='78', service_code='9999', type='fixed', unit=10, service_name='未参照', category='other')
        free_id = free.id
        free.delete()
        self.assertFalse(AddOnService.objects.filter(id=free_id).exists())
        with self.assertRaises(ValidationError):
            AddOnService.objects.filter(id=self.addon.id).delete()

    def test_csv_import_new_version(self):
        header = 'service_type_code,service_code,type,unit,rate,service_name,price,category,is_tax,insurance_type,apply_unit,medical_deduction,valid_from'
        row = '78,6107,fixed,150,,処遇改善加算,,treatment,false,care,daily,false,2026-04-01'
        created, updated = import_addon_csv(header + '\n' + row + '\n')
        self.assertEqual((created, updated), (1, 0))
        self.addon.refresh_from_db()
        self.assertEqual(self.addon.unit, 100)
        self.assertTrue(AddOnService.objects.filter(service_code='6107', valid_from=date(2026, 4, 1), unit=150).exists())

    def test_price_override_legacy_and_snapshot(self):
        OfficeAddOnSetting.objects.create(office=self.office, addon=self.addon, price_override=12345)
        summary = self.plan.get_addon_summary
        self.assertEqual(summary[str(self.addon.id)]['addon'].price, 12345)
        self.record.reapply_master()
        self.plan.refresh_from_db()
        value = list(self.plan.actual_json['1']['addon'].values())[0]
        self.assertEqual(value['price'], 12345)

    def test_csv_example_row_rejected(self):
        from dashboard.views.addon_csv import COLUMNS, EXAMPLE
        before = AddOnService.objects.count()
        text = ','.join(COLUMNS) + '\n' + ','.join(EXAMPLE) + '\n'
        with self.assertRaises(ValueError):
            import_addon_csv(text)
        self.assertEqual(AddOnService.objects.count(), before)
        self.assertFalse(AddOnService.objects.filter(service_name='例:加算名').exists())

    def test_csv_empty_service_code_rejected(self):
        header = 'service_type_code,service_code,type,unit,rate,service_name,price,category,is_tax,insurance_type,apply_unit,medical_deduction,valid_from'
        row = '78,,fixed,150,,テスト加算,,treatment,false,care,daily,false,2026-04-01'
        before = AddOnService.objects.count()
        with self.assertRaises(ValueError):
            import_addon_csv(header + '\n' + row + '\n')
        self.assertEqual(AddOnService.objects.count(), before)

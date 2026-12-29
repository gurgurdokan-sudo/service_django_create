import json
from django.test import TestCase
from dashboard.models import Office, OfficeAddOnSetting
from employees.models import Staff

class OfficeSettingAdminTest(TestCase):
    fixtures = ['demo']
    def setUp(self):
        self.admin = Staff.objects.create(username='root_admin', is_superuser=True, is_staff=True, can_delete=True)
        self.staff = Staff.objects.create(username='staff_a2', office_id=9001, can_delete=True)
    def test_admin_unselected_error(self):
        self.client.force_login(self.admin)
        r = self.client.get('/office_setting/')
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, '事務所を選択してください')
        self.assertIsNone(r.context['office'])
        r = self.client.get('/office_setting/?office_id=')
        self.assertEqual(r.status_code, 200)
        self.assertIsNone(r.context['office'])
        r = self.client.get('/office_setting/?office_id=999999')
        self.assertEqual(r.status_code, 200)
        self.assertIsNone(r.context['office'])
    def test_admin_can_view_other_office(self):
        self.client.force_login(self.admin)
        r = self.client.get('/office_setting/?office_id=9002')
        self.assertEqual(r.context['office'].pk, 9002)
        self.assertContains(r, 'office-select')
    def test_non_admin_own_only(self):
        self.client.force_login(self.staff)
        r = self.client.get('/office_setting/?office_id=9002')
        self.assertEqual(r.context['office'].pk, 9001)
        self.assertNotContains(r, 'office-select')
    def test_admin_addon_update_targets_selected(self):
        self.client.force_login(self.admin)
        addon_id = OfficeAddOnSetting.objects.filter(office_id=9002).first().addon_id
        r = self.client.patch('/office_addon_setting_api/', data=json.dumps({'office_id': 9002, 'addon_id': addon_id, 'is_enabled': False}), content_type='application/json')
        self.assertEqual(r.status_code, 200, r.content)
        self.assertFalse(OfficeAddOnSetting.objects.get(office_id=9002, addon_id=addon_id).is_enabled)
    def test_admin_addon_update_unselected_rejected(self):
        self.client.force_login(self.admin)
        addon_id = OfficeAddOnSetting.objects.filter(office_id=9002).first().addon_id
        before = OfficeAddOnSetting.objects.get(office_id=9002, addon_id=addon_id).is_enabled
        r = self.client.patch('/office_addon_setting_api/', data=json.dumps({'office_id': '', 'addon_id': addon_id, 'is_enabled': not before}), content_type='application/json')
        self.assertEqual(r.status_code, 400)
        self.assertEqual(OfficeAddOnSetting.objects.get(office_id=9002, addon_id=addon_id).is_enabled, before)

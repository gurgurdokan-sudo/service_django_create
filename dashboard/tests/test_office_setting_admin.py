from django.test import TestCase
from employees.models import Staff

class OfficeSwitchTest(TestCase):
    fixtures = ['demo']
    def setUp(self):
        self.admin = Staff.objects.create(username='root_admin', is_superuser=True, is_staff=True, can_delete=True, office_id=9001)
        self.staff = Staff.objects.create(username='staff_a2', office_id=9001, can_delete=True)
    def test_admin_post_office_only_changes_own_fk(self):
        self.client.force_login(self.admin)
        r = self.client.post('/office_setting/', {'switch_office': '1', 'office_id': '9002'})
        self.assertEqual(r.status_code, 302)
        self.admin.refresh_from_db()
        self.assertEqual(self.admin.office_id, 9002)
        r = self.client.get('/office_setting/')
        self.assertEqual(r.context['office'].pk, 9002)
        self.assertContains(r, '事務所を選択してください')
    def test_admin_unselected_no_change(self):
        self.client.force_login(self.admin)
        for value in ['', '999999', 'abc']:
            r = self.client.post('/office_setting/', {'switch_office': '1', 'office_id': value})
            self.assertEqual(r.status_code, 302)
            self.admin.refresh_from_db()
            self.assertEqual(self.admin.office_id, 9001)
    def test_non_admin_cannot_switch(self):
        self.client.force_login(self.staff)
        r = self.client.get('/office_setting/')
        self.assertNotContains(r, 'office-select')
        r = self.client.post('/office_setting/', {'switch_office': '1', 'office_id': '9002'})
        self.assertEqual(r.status_code, 302)
        self.staff.refresh_from_db()
        self.assertEqual(self.staff.office_id, 9001)

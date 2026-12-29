from datetime import date

from django.test import TestCase
from rest_framework.test import APIRequestFactory as RequestFactory

from dashboard.models import Office, OfficeUser, ServiceMonthlyRecord, UseUser
from dashboard.services.office_scope import scoped_users
from employees.models import Staff
from .base import BaseTestCase


class OfficeUserScopingTest(BaseTestCase):
    def setUp(self):
        self.office_b = Office.objects.create(name='事業所B', office_number=999999999, service_type_code=79, municipality=self.municipality)
        self.shared = self.user1
        self.only_b = UseUser.objects.create(name='Bのみ利用者', insured_number='1111111111', care_manager=self.care_manager, date_of_birth=date(1940,1,1))
        OfficeUser.objects.create(office=self.office, user=self.shared)
        OfficeUser.objects.create(office=self.office_b, user=self.shared)
        OfficeUser.objects.create(office=self.office_b, user=self.only_b)
        self.staff_a = Staff.objects.create_user(username='staff_a_test', password='x', office=self.office)
        self.staff_b = Staff.objects.create_user(username='staff_b_test', password='x', office=self.office_b)

    def _request(self, staff):
        req = RequestFactory().get('/')
        req.user = staff
        return req

    def test_same_user_records_two_offices_same_month(self):
        ServiceMonthlyRecord.objects.create(office=self.office_b, user=self.shared, date=self.record.date)
        self.assertEqual(ServiceMonthlyRecord.objects.filter(user=self.shared, date=self.record.date).count(), 2)

    def test_user_list_scoping(self):
        ids_a = set(scoped_users(self._request(self.staff_a)).values_list('id', flat=True))
        ids_b = set(scoped_users(self._request(self.staff_b)).values_list('id', flat=True))
        self.assertIn(self.shared.id, ids_a); self.assertIn(self.shared.id, ids_b)
        self.assertNotIn(self.only_b.id, ids_a); self.assertIn(self.only_b.id, ids_b)

    def test_archive_one_office_not_other(self):
        link_a = OfficeUser.objects.get(office=self.office, user=self.shared)
        link_a.is_archived = True; link_a.save()
        self.assertNotIn(self.shared.id, set(scoped_users(self._request(self.staff_a)).values_list('id', flat=True)))
        self.assertIn(self.shared.id, set(scoped_users(self._request(self.staff_b)).values_list('id', flat=True)))


class DemoFixtureTest(TestCase):
    fixtures = ['demo']

    def test_demo_fixture_loads(self):
        from dashboard.models import Certificate, OfficeMonthlyBilling, PublicAssistance, ServicePlan
        self.assertEqual(Office.objects.filter(pk__in=[9001, 9002]).count(), 2)
        self.assertTrue(OfficeUser.objects.filter(user_id=9001).count() >= 2)
        self.assertTrue(UseUser.objects.filter(pk__gte=9001).count() >= 6)
        self.assertTrue(Certificate.objects.filter(pk__gte=9001).exists())
        self.assertTrue(PublicAssistance.objects.filter(pk__gte=9001).exists())
        self.assertTrue(ServiceMonthlyRecord.objects.filter(pk__gte=9001).exists())
        self.assertTrue(ServicePlan.objects.filter(pk__gte=9001).exists())
        self.assertTrue(OfficeMonthlyBilling.objects.filter(pk__gte=9001).exists())
        staff = Staff.objects.get(username='demo_admin_a')
        self.assertFalse(staff.is_superuser); self.assertFalse(staff.can_delete)
        self.assertTrue(staff.check_password('demo1234'))
        self.assertEqual(Staff.objects.filter(office_id=9001).count(), 2)
        self.assertEqual(Staff.objects.filter(office_id=9002).count(), 2)


class DemoFixtureTest(TestCase):
    fixtures = ['demo']

    def test_demo_fixture_loads(self):
        from dashboard.models import Certificate, OfficeMonthlyBilling, PublicAssistance, ServicePlan
        self.assertEqual(Office.objects.filter(pk__in=[9001, 9002]).count(), 2)
        self.assertTrue(OfficeUser.objects.filter(user_id=9001).count() >= 2)
        self.assertTrue(UseUser.objects.filter(pk__gte=9001).count() >= 6)
        self.assertTrue(Certificate.objects.filter(pk__gte=9001).exists())
        self.assertTrue(PublicAssistance.objects.filter(pk__gte=9001).exists())
        self.assertTrue(ServiceMonthlyRecord.objects.filter(pk__gte=9001).exists())
        self.assertTrue(ServicePlan.objects.filter(pk__gte=9001).exists())
        self.assertTrue(OfficeMonthlyBilling.objects.filter(pk__gte=9001).exists())
        staff = Staff.objects.get(username='demo_admin_a')
        self.assertFalse(staff.is_superuser); self.assertFalse(staff.can_delete)
        self.assertTrue(staff.check_password('demo1234'))
        self.assertEqual(Staff.objects.filter(office_id=9001).count(), 2)
        self.assertEqual(Staff.objects.filter(office_id=9002).count(), 2)
        plan = ServicePlan.objects.get(pk=9002)
        self.assertEqual(plan.schedule_json, {'1':'1','8':'1','15':'1','22':'1'})
        self.assertIsNotNone(plan.cert); self.assertEqual(plan.care_level, plan.cert.care_level)
        record = ServiceMonthlyRecord.objects.get(pk=9002)
        self.assertGreater(record.total_units, 0); self.assertGreaterEqual(record.user_share_amount, 0)
        self.assertEqual(record.total_cost, record.benefit_amount + record.user_share_amount)

class DiaryOfficeScopingTest(TestCase):
    fixtures = ['demo']
    def test_event_and_public_scope(self):
        from diary.models import Entry
        from diary.api import public_entries
        from rest_framework.test import APIRequestFactory as RequestFactory
        self.assertTrue(Entry.objects.filter(office_id=9001, user__isnull=True).exists())
        self.assertFalse(Entry.objects.filter(office_id=9002, pk=9003).exists())
        import json
        rf = RequestFactory()
        data = json.loads(public_entries(rf.get('/diary/api/public_entries/')).render().content)
        titles = [e.get('title') for e in data]
        self.assertNotIn('デモ日報B', titles)
        data2 = json.loads(public_entries(rf.get('/diary/api/public_entries/', {'office': '9002'})).render().content)
        titles2 = [e.get('title') for e in data2]
        self.assertIn('デモ日報B', titles2)

class DiaryDeleteAnd403Test(TestCase):
    fixtures = ['demo']
    def test_delete_demo_entry_and_403_page(self):
        from django.test import Client, RequestFactory, override_settings
        from employees.models import Staff
        from diary.models import Entry
        from app.views import handler403
        req = RequestFactory().get('/x/'); from django.contrib.auth.models import AnonymousUser; req.user = AnonymousUser(); resp = handler403(req)
        self.assertEqual(resp.status_code, 403)
        staff = Staff.objects.get(username='demo_admin_a')
        staff.can_delete = True; staff.save()
        c = Client(); c.force_login(staff)
        r = c.get('/diary/entry/9001/delete/')
        print('DELETE GET', r.status_code)
        r = c.post('/diary/entry/9001/delete/')
        print('DELETE POST', r.status_code, Entry.objects.filter(pk=9001).exists())
        self.assertFalse(Entry.objects.filter(pk=9001).exists())

class DiarySyncSlackButtonTest(TestCase):
    fixtures = ['demo']
    def test_button_and_view(self):
        from unittest.mock import patch
        from django.test import Client
        from employees.models import Staff
        staff = Staff.objects.get(username='demo_admin_a')
        c = Client(); c.force_login(staff)
        self.assertNotContains(c.get('/diary/daily_report_list/'), 'Slackから取り込み')
        staff.can_delete = True; staff.save()
        self.assertContains(c.get('/diary/daily_report_list/'), 'Slackから取り込み')
        with patch('diary.views.call_command') as mock:
            mock.side_effect = lambda *a, **k: k['stdout'].write('完了: 新規 1 件 / スキップ 2 件')
            r = c.post('/diary/sync-slack/')
            self.assertEqual(r.status_code, 302)
            args, kwargs = mock.call_args
            self.assertEqual(kwargs['office_id'], 9001)
        anon = Client().post('/diary/sync-slack/')
        self.assertEqual(anon.status_code, 302)

class ExcelValidationSnapshotTest(TestCase):
    fixtures = ['demo']
    def test_snapshot_dict_addon_passes(self):
        import json
        from django.test import RequestFactory
        from dashboard.api import validate_monthly_record
        req = RequestFactory().get('/x/', {'year': '2026', 'month': '12'})
        data = json.loads(validate_monthly_record(req, 9002).content)
        self.assertEqual(data.get('errors'), [], data)

class CalendarStaffScopeTest(TestCase):
    fixtures = ['demo']
    def setUp(self):
        self.client.force_login(Staff.objects.get(username='demo_admin_a'))
    def test_calendar_options_scoped(self):
        r = self.client.get('/employees/calendar/')
        self.assertEqual(r.status_code, 200)
        self.assertEqual({s.office_id for s in r.context['staff_options']}, {9001})
        uids = {u.id for u in r.context['care_user_options']}
        self.assertIn(9001, uids); self.assertNotIn(9004, uids)
    def test_employee_list_scoped(self):
        r = self.client.get('/employees/')
        self.assertEqual({s.office_id for s in r.context['employees']}, {9001})
    def test_attendance_and_unsubmitted_scoped(self):
        for url in ['/employees/attendances/', '/employees/reports/unsubmitted/']:
            r = self.client.get(url)
            self.assertEqual(r.status_code, 200, url)
            for row in r.context.get('rows', []):
                emp = row.get('employee') if isinstance(row, dict) else getattr(row, 'employee', None)
                if emp is not None:
                    self.assertEqual(emp.office_id, 9001, url)
    def test_cross_office_assignment_save_rejected(self):
        import json
        b_staff = Staff.objects.get(username='demo_admin_b')
        r = self.client.post('/employees/api/assignments/save/', data=json.dumps({'employee': b_staff.id, 'user': 9004, 'date': '2026-12-01', 'start_time': '09:00', 'end_time': '15:00'}), content_type='application/json')
        self.assertIn(r.status_code, (400, 404))

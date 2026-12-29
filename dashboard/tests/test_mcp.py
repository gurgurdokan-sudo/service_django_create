import json
from django.test import TestCase, override_settings

@override_settings(MCP_API_TOKENS={'test-token-a': 9001})
class McpTest(TestCase):
    fixtures = ['demo']
    def call(self, method, params=None, token='test-token-a'):
        return self.client.post('/mcp/', data=json.dumps({'jsonrpc': '2.0', 'id': 1, 'method': method, 'params': params or {}}),
                                content_type='application/json', HTTP_AUTHORIZATION='Bearer ' + token)
    def test_initialize_and_tools_list(self):
        r = self.call('initialize', {'protocolVersion': '2025-03-26'})
        self.assertEqual(r.status_code, 200)
        self.assertIn('protocolVersion', r.json()['result'])
        r = self.call('tools/list')
        names = [t['name'] for t in r.json()['result']['tools']]
        self.assertEqual(len(names), 5)
    def test_list_users_scoped(self):
        r = self.call('tools/call', {'name': 'list_users', 'arguments': {}})
        data = r.json()['result']['structuredContent']
        ids = {u['id'] for u in data['users']}
        self.assertIn(9001, ids); self.assertNotIn(9004, ids)
    def test_wrong_token_401(self):
        self.assertEqual(self.call('tools/list', token='wrong').status_code, 401)
    def test_cross_office_user_rejected(self):
        r = self.call('tools/call', {'name': 'get_monthly_record', 'arguments': {'user_id': 9004, 'year': 2026, 'month': 12}})
        self.assertTrue(r.json()['result']['isError'])

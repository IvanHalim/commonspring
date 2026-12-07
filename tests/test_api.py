import json

from fastapi.testclient import TestClient

from commonspring.app import create_app
from commonspring.schemas import CircleCreate
from .support import BaseCase, PASSWORD


class APITests(BaseCase):
    def setUp(self):
        super().setUp()
        self.app = create_app(self.path, clock=self.clock)
        self.client = TestClient(self.app)
        self.addCleanup(self.client.close)
        self.sign_in("alice")

    def sign_in(self, user):
        result = self.client.post('/api/login', json={"email": f"{user}@example.test", "password": PASSWORD})
        self.assertEqual(result.status_code, 200)
        self.csrf = result.json()["csrf_token"]

    def post(self, path, data=None):
        return self.client.post('/api' + path, json=data or {}, headers={"X-CSRF-Token": self.csrf})

    def test_session_cookie_and_security_headers(self):
        response = self.client.post('/api/login', json={"email":"alice@example.test","password":PASSWORD})
        cookie = response.headers["set-cookie"].lower()
        self.assertIn('httponly', cookie)
        self.assertIn('samesite=strict', cookie)
        self.assertEqual(response.headers['cache-control'], 'no-store')
        self.assertIn("frame-ancestors 'none'", response.headers['content-security-policy'])

    def test_missing_csrf_rejected(self):
        response = self.client.post(f'/api/circles/{self.circle}/contributions', json={"amount":100,"reference":"csrf-test"})
        self.assertEqual(response.status_code, 403)
        self.assertEqual(self.funds()["balance"], 0)

    def test_cross_origin_change_rejected(self):
        response = self.client.post('/api/logout', json={}, headers={"Origin":"https://malicious.example","X-CSRF-Token":self.csrf})
        self.assertEqual(response.status_code, 403)
        self.assertEqual(self.client.get('/api/me').status_code, 200)

    def test_logout_invalidates_server_session(self):
        old_cookie = self.client.cookies.get('commonspring_session')
        self.assertEqual(self.post('/logout').status_code, 200)
        self.client.cookies.set('commonspring_session', old_cookie)
        self.assertEqual(self.client.get('/api/me').status_code, 401)

    def test_origin_scheme_and_malformed_origin_rejected(self):
        for origin in ['https://testserver', 'null', 'http://[invalid']:
            response = self.client.post('/api/logout', json={}, headers={
                'Origin': origin, 'X-CSRF-Token': self.csrf})
            self.assertEqual(response.status_code, 403)
        self.assertEqual(self.client.get('/api/me').status_code, 200)

    def test_invite_preview_uses_body_and_does_not_consume_token(self):
        token = self.post(f'/circles/{self.circle}/invites').json()['token']
        for _ in range(2):
            preview = self.post('/invites/preview', {'token': token})
            self.assertEqual(preview.status_code, 200)
            self.assertNotIn(token, str(preview.request.url))
            self.assertNotIn(token, preview.text)
        self.assertEqual(self.client.get('/api/invites/' + token).status_code, 404)

    def test_expired_sessions_rejected(self):
        self.clock.advance(12 * 3600)
        self.assertEqual(self.client.get('/api/me').status_code, 401)

    def test_private_fields_absent_from_every_member_response(self):
        request = self.request()
        self.svc.comment('bob', request, 'VERY-PRIVATE-COMMENT', 'private')
        self.svc.comment('bob', request, 'A public applicant comment.', 'circle')
        self.sign_in('cara')
        circle = self.client.get(f'/api/circles/{self.circle}').json()
        detail = self.client.get(f'/api/requests/{request}').json()
        combined = json.dumps([circle, detail, self.client.get('/api/notifications').json()])
        self.assertNotIn('PRIVATE-MEDICAL-NOTE', combined)
        self.assertNotIn('VERY-PRIVATE-COMMENT', combined)
        self.assertNotIn('private_details', json.dumps(detail))
        self.assertNotIn('applicant_id', json.dumps(detail))
        self.assertEqual(detail['applicant_name'], 'Circle member')
        self.assertEqual(detail['comments'][0]['author_name'], 'Applicant')
        self.sign_in('bob')
        self.assertEqual(self.client.get(f'/api/requests/{request}').json()['private_details'], 'PRIVATE-MEDICAL-NOTE')

    def test_private_comment_cannot_be_posted_by_other_member(self):
        request = self.request()
        self.sign_in('cara')
        self.assertEqual(self.post(f'/requests/{request}/comments', {"body":"A private question","audience":"private"}).status_code,403)

    def test_cross_circle_access_blocked_across_routes(self):
        private = self.svc.create_circle('alice', CircleCreate(name='Private circle', description='An isolated private fund.', accept_rules=True))["id"]
        self.svc.contribute('alice', private, 100, 'private-contribution')
        self.sign_in('bob')
        for path in [f'/api/circles/{private}', f'/api/circles/{private}/ledger.csv']:
            self.assertEqual(self.client.get(path).status_code, 404)
        self.assertEqual(self.post(f'/circles/{private}/contributions', {"amount":100,"reference":"intruder-attempt"}).status_code,404)

    def test_member_cannot_pay_promote_or_reverse(self):
        entry = self.contribute()
        request = self.approve()
        self.sign_in('cara')
        self.assertEqual(self.post(f'/requests/{request}/pay').status_code,403)
        self.assertEqual(self.post(f'/circles/{self.circle}/members/dan/promote').status_code,403)
        self.assertEqual(self.post(f'/circles/{self.circle}/ledger/{entry["id"]}/reverse', {"reason":"A fraudulent correction request"}).status_code,403)

    def test_strict_money_and_extra_fields_validation(self):
        for value in [1.5, '100', True, 0, -10]:
            with self.subTest(value=value):
                self.assertEqual(self.post(f'/circles/{self.circle}/contributions', {"amount":value,"reference":"invalid-amount"}).status_code,422)
        self.assertEqual(self.post(f'/circles/{self.circle}/contributions', {"amount":100,"reference":"invalid-extra","role":"steward"}).status_code,422)

    def test_account_registration_and_password_whitespace(self):
        password = '  A password with spaces!  '
        response = self.client.post('/api/register', json={"name":" New User ","email":" New@Example.test ","password":password})
        self.assertEqual(response.status_code,201)
        self.assertEqual(response.json()['user']['name'],'New User')
        self.assertEqual(self.client.post('/api/login', json={"email":"new@example.test","password":password.strip()}).status_code,401)
        self.assertEqual(self.client.post('/api/login', json={"email":"new@example.test","password":password}).status_code,200)

    def test_failed_logins_are_limited(self):
        for _ in range(8):
            self.assertEqual(self.client.post('/api/login',json={"email":"bob@example.test","password":"incorrect"}).status_code,401)
        self.assertEqual(self.client.post('/api/login',json={"email":"bob@example.test","password":PASSWORD}).status_code,429)
        self.clock.advance(901)
        self.assertEqual(self.client.post('/api/login',json={"email":"bob@example.test","password":PASSWORD}).status_code,200)

    def test_csv_formula_escaping_and_private_names(self):
        with self.db.transaction(write=True) as conn:
            conn.execute("UPDATE users SET name='=DANGEROUS()' WHERE id='bob'")
        self.contribute(100,user='bob')
        csv = self.client.get(f'/api/circles/{self.circle}/ledger.csv').text
        self.assertIn("'=DANGEROUS()", csv)
        self.sign_in('cara')
        csv = self.client.get(f'/api/circles/{self.circle}/ledger.csv').text
        self.assertNotIn('DANGEROUS', csv)
        self.assertIn('Circle member', csv)

    def test_history_survives_application_restart(self):
        self.contribute()
        app = create_app(self.path, clock=self.clock)
        service = app.state.service
        self.assertEqual(service.circle_detail('alice',self.circle)['funds']['balance'],1000)

    def test_api_and_static_assets_are_available(self):
        for path in ['/', '/static/app.js', '/static/styles.css', '/static/favicon.svg', '/api/health', '/api/openapi.json']:
            self.assertEqual(self.client.get(path).status_code,200,path)
        self.assertEqual(self.client.get('/api/health').json()['money_mode'],'simulation')

    def test_no_account_data_without_session(self):
        with TestClient(self.app) as anonymous:
            for path in ['/api/circles','/api/notifications',f'/api/circles/{self.circle}']:
                self.assertEqual(anonymous.get(path).status_code,401)

    def test_unsafe_content_type_and_host_rejected(self):
        self.assertEqual(self.client.post('/api/login',content='x=1').status_code,415)
        self.assertEqual(self.client.get('/api/health',headers={'Host':'untrusted.example'}).status_code,400)

    def test_notification_read_and_departure(self):
        self.request()
        self.sign_in('cara')
        self.assertTrue(self.client.get('/api/notifications').json())
        self.post('/notifications/read')
        self.assertTrue(all(n['read_at'] for n in self.client.get('/api/notifications').json()))
        self.post(f'/circles/{self.circle}/leave')
        self.assertEqual(self.client.get('/api/notifications').json(),[])

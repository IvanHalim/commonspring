from fastapi.testclient import TestClient

from commonspring.app import create_app
from .support import BaseCase, PASSWORD


class ApiCase(BaseCase):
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


    def enroll_current(self):
        from commonspring.protection import Protection
        secret=self.post('/security/enroll',{'password':PASSWORD}).json()['secret']
        code=Protection.code(secret,self.clock()//30)
        result=self.post('/security/confirm',{'password':PASSWORD,'code':code})
        self.assertEqual(result.status_code,200,result.text)
        return secret,result.json()['recovery_codes']

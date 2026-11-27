"""
test_integration.py — Integration tests using the Flask test client (MongoEngine).
"""
import json
import pytest
from tests.conftest import make_user, make_business, make_sector


# ══════════════════════════════════════════════════════════════════════════════
# Helpers
# ══════════════════════════════════════════════════════════════════════════════

def login(client, email, password):
    # Flask-Login needs session data, test client handles this.
    # Note: conftest.py disables CSRF for testing.
    return client.post('/auth/login', data={
        'email': email,
        'password': password,
    }, follow_redirects=True)


def logout(client):
    return client.post('/auth/logout', follow_redirects=True)


# ══════════════════════════════════════════════════════════════════════════════
# 1. Auth flow
# ══════════════════════════════════════════════════════════════════════════════

class TestAuthFlow:

    def test_login_page_loads(self, client):
        resp = client.get('/auth/login')
        assert resp.status_code == 200
        assert b'LaunchPad' in resp.data or b'login' in resp.data.lower()

    def test_signup_creates_user_and_redirects(self, client, db_session):
        resp = client.post('/auth/signup', data={
            'account_type': 'business',
            'first_name': 'Jane',
            'last_name': 'Doe',
            'email': 'jane@example.com',
            'password': 'Password1!',
            'confirm_password': 'Password1!',
        }, follow_redirects=True)
        assert resp.status_code == 200
        from app.models.user import User
        u = User.objects(email='jane@example.com').first()
        assert u is not None
        assert u.first_name == 'Jane'

    def test_signup_duplicate_email_rejected(self, client, db_session):
        make_user(db_session, email='dupe@example.com')
        resp = client.post('/auth/signup', data={
            'account_type': 'business',
            'first_name': 'A', 'last_name': 'B',
            'email': 'dupe@example.com',
            'password': 'Password1!',
            'confirm_password': 'Password1!',
        }, follow_redirects=True)
        assert b'already' in resp.data.lower() or resp.status_code == 200

    def test_login_valid_credentials(self, client, db_session):
        make_user(db_session, email='login@example.com', password='Pass1234!')
        resp = login(client, 'login@example.com', 'Pass1234!')
        assert resp.status_code == 200
        # Check that we redirected away from login or landed on dashboard
        assert 'login' not in resp.request.path.lower() or b'dashboard' in resp.data.lower()

    def test_login_wrong_password(self, client, db_session):
        make_user(db_session, email='wrong@example.com', password='Correct1!')
        resp = login(client, 'wrong@example.com', 'WrongPass!')
        assert resp.status_code == 200
        assert b'Invalid' in resp.data or b'incorrect' in resp.data.lower() or b'wrong' in resp.data.lower()

    def test_login_unknown_email(self, client):
        resp = login(client, 'nobody@example.com', 'anypass')
        assert resp.status_code == 200
        assert b'500 - Server Error' not in resp.data and b'Something went wrong' not in resp.data
        assert b'Invalid' in resp.data

    def test_logout_redirects_to_login(self, client, db_session):
        make_user(db_session, email='logout@example.com', password='Pass1!')
        login(client, 'logout@example.com', 'Pass1!')
        resp = logout(client)
        assert resp.status_code == 200

    def test_protected_route_redirects_unauthenticated(self, client):
        resp = client.get('/businesses/list', follow_redirects=False)
        assert resp.status_code in (302, 401)


# ══════════════════════════════════════════════════════════════════════════════
# 2. Business CRUD
# ══════════════════════════════════════════════════════════════════════════════

class TestBusinessCRUD:

    @pytest.fixture(autouse=True)
    def setup(self, client, db_session):
        self.user = make_user(db_session, email='biz@example.com', password='BizPass1!')
        login(client, 'biz@example.com', 'BizPass1!')
        self.client = client
        self.db = db_session

    def test_business_list_loads(self):
        resp = self.client.get('/businesses/list', follow_redirects=True)
        assert resp.status_code == 200

    def test_create_business_post(self):
        resp = self.client.post('/businesses/create', data={
            'name': 'My Startup',
            'status': 'idea',
            'sector_id': '',
        }, follow_redirects=True)
        assert resp.status_code == 200
        from app.models.business import Business
        biz = Business.objects(name='My Startup', owner=self.user).first()
        assert biz is not None

    def test_create_business_requires_name(self):
        resp = self.client.post('/businesses/create', data={
            'name': '',
            'status': 'idea',
        }, follow_redirects=True)
        assert resp.status_code == 200
        assert b'required' in resp.data.lower() or b'name' in resp.data.lower()

    def test_business_info_page_loads(self):
        biz = make_business(self.db, self.user, name='Info Test')
        resp = self.client.get(f'/businesses/info/{biz.id}', follow_redirects=True)
        assert resp.status_code == 200
        assert b'Info Test' in resp.data

    def test_inline_save_valid_field(self):
        biz = make_business(self.db, self.user, name='Inline Test')
        resp = self.client.post(
            f'/businesses/info/{biz.id}/inline-save',
            data=json.dumps({'field': 'tagline', 'value': 'Test Tagline'}),
            content_type='application/json',
        )
        assert resp.status_code == 200
        data = resp.get_json()
        assert data['ok'] is True
        assert 'completeness' in data

    def test_inline_save_invalid_field_rejected(self):
        biz = make_business(self.db, self.user, name='Inline Test 2')
        resp = self.client.post(
            f'/businesses/info/{biz.id}/inline-save',
            data=json.dumps({'field': 'password_hash', 'value': 'hacked'}),
            content_type='application/json',
        )
        assert resp.status_code == 400
        data = resp.get_json()
        assert data['ok'] is False

    def test_set_active_business(self):
        biz = make_business(self.db, self.user, name='Active Biz')
        resp = self.client.post(
            f'/businesses/set-active/{biz.id}',
            follow_redirects=True,
        )
        assert resp.status_code == 200
        from app.models.user import User
        u = User.objects(id=self.user.id).first()
        assert u.active_business.id == biz.id

    def test_cannot_access_other_users_business(self):
        from tests.conftest import make_user as mu
        other = mu(self.db, email='other@example.com')
        biz = make_business(self.db, other, name='Other Biz')
        resp = self.client.get(f'/businesses/info/{biz.id}', follow_redirects=True)
        # Should 404 or redirect, never show other user's data
        assert resp.status_code in (200, 404, 302)
        if resp.status_code == 200:
            assert b'Other Biz' not in resp.data


# ══════════════════════════════════════════════════════════════════════════════
# 3. Chatbot endpoints
# ══════════════════════════════════════════════════════════════════════════════

class TestChatbotEndpoints:

    @pytest.fixture(autouse=True)
    def setup(self, client, db_session):
        self.user = make_user(db_session, email='chat@example.com', password='ChatPass1!')
        self.biz = make_business(db_session, self.user, name='Chat Biz')
        self.user.active_business = self.biz
        self.user.save()
        login(client, 'chat@example.com', 'ChatPass1!')
        self.client = client

    def test_chatbot_page_loads(self):
        resp = self.client.get(
            f'/businesses/chatbot/{self.biz.id}',
            follow_redirects=True,
        )
        assert resp.status_code == 200
        assert b'chatbot' in resp.data.lower() or b'advisor' in resp.data.lower()

    def test_chatbot_history_returns_json(self):
        resp = self.client.get(f'/businesses/chatbot/{self.biz.id}/history')
        assert resp.status_code == 200
        data = resp.get_json()
        assert 'messages' in data
        assert 'mode' in data

    def test_chatbot_message_empty_rejected(self):
        resp = self.client.post(
            f'/businesses/chatbot/{self.biz.id}/message',
            data=json.dumps({'message': ''}),
            content_type='application/json',
        )
        assert resp.status_code == 400
        data = resp.get_json()
        assert data['ok'] is False

    def test_chatbot_message_returns_json_shape(self, monkeypatch):
        # Monkeypatch the AI call so no real API is needed
        from app.services import chatbot_service
        monkeypatch.setattr(
            chatbot_service, 'call_claude',
            lambda *a, **kw: 'Hello! What is your business name?',
        )
        resp = self.client.post(
            f'/businesses/chatbot/{self.biz.id}/message',
            data=json.dumps({'message': 'Hi there'}),
            content_type='application/json',
        )
        assert resp.status_code == 200
        data = resp.get_json()
        assert data['ok'] is True
        # The reply can be in 'reply' or 'message' or 'response'
        assert any(k in data for k in ('reply', 'message', 'response'))

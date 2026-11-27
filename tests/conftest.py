"""
conftest.py — shared pytest fixtures for LaunchPad tests (MongoEngine).
"""
import os
import pytest
import mongoengine

# Set test environment variables
os.environ.setdefault('SECRET_KEY', 'test-secret-key')
os.environ.setdefault('WTF_CSRF_ENABLED', 'False')
os.environ.setdefault('ANTHROPIC_API_KEY', 'test-key')
os.environ.setdefault('ANTHROPIC_ENABLED', 'false')
os.environ.setdefault('AI_FALLBACK_ENABLED', 'false')
os.environ.setdefault('SCHEDULER_ENABLED', 'false')
os.environ.setdefault('MONGO_URI', 'mongodb://localhost:27017/launchpad_test?serverSelectionTimeoutMS=1000')
os.environ.setdefault('MONGODB_SETTINGS', '{"host": "mongodb://localhost:27017/launchpad_test?serverSelectionTimeoutMS=1000"}')


def _mongo_available(uri: str) -> bool:
    if os.environ.get('USE_MONGOMOCK', '').lower() in ('1', 'true', 'yes'):
        return False
    import pymongo
    try:
        probe = pymongo.MongoClient(uri, serverSelectionTimeoutMS=500)
        probe.admin.command('ping')
        probe.close()
        return True
    except Exception:
        return False


_USE_MONGOMOCK = not _mongo_available(os.environ['MONGO_URI'])


@pytest.fixture(scope='session')
def app():
    if _USE_MONGOMOCK:
        import mongomock
        from app.extensions import db as database

        def _mock_init_app(flask_app):
            mongoengine.disconnect_all()
            mongoengine.connect(
                'launchpad_test',
                host='mongodb://localhost/launchpad_test',
                mongo_client_class=mongomock.MongoClient,
            )

        database.init_app = _mock_init_app

    from app import create_app
    application = create_app('default')
    # Force test settings
    application.config.update(
        TESTING=True,
        WTF_CSRF_ENABLED=False,
        MONGODB_SETTINGS={'host': os.environ['MONGO_URI']},
        SCHEDULER_ENABLED=False,
    )
    return application


@pytest.fixture(scope='session')
def _db(app):
    """Session-scoped DB — uses local MongoDB when available, otherwise mongomock."""
    from app.extensions import db as database

    mongoengine.disconnect_all()
    if _USE_MONGOMOCK:
        import mongomock
        mongoengine.connect(
            'launchpad_test',
            host='mongodb://localhost/launchpad_test',
            mongo_client_class=mongomock.MongoClient,
        )
    else:
        mongoengine.connect('launchpad_test', host=os.environ['MONGO_URI'])
    yield database
    mongoengine.disconnect_all()


@pytest.fixture
def db_session(_db, app):
    """
    Per-test fixture: wipes all collections in the test database.
    """
    db = mongoengine.get_db()
    for collection_name in db.list_collection_names():
        if not collection_name.startswith('system.'):
            db[collection_name].delete_many({})
    yield _db


@pytest.fixture
def client(app, db_session):
    return app.test_client()


@pytest.fixture
def app_ctx(app, _db):
    with app.app_context():
        yield


# ── Factory helpers ────────────────────────────────────────────────────────────

def make_user(db_session, email='test@example.com', password='Password1!',
              first_name='Test', last_name='User', is_funder=False):
    from app.models.user import User
    u = User(
        email=email,
        first_name=first_name,
        last_name=last_name,
        is_funder=is_funder,
    )
    u.set_password(password)
    u.save()
    return u


def make_business(db_session, user, name='Test Business', status='idea'):
    from app.models.business import Business
    # In MongoEngine, 'owner' is the field name, not 'user_id'
    b = Business(owner=user, name=name, status=status)
    b.save()
    return b


def make_sector(db_session, name='Technology', slug='information'):
    from app.models.business import BusinessSector
    s = BusinessSector(name=name, slug=slug)
    s.save()
    return s

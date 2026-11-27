"""
Run once after flask db upgrade to seed reference data.
Usage: python seed_db.py
"""
import os
from app import create_app
from app.extensions import db
from app.models.business import BusinessSector

SECTORS = [
    ('Retail', 'retail'),
    ('Agriculture / Food', 'agriculture-food'),
    ('Construction', 'construction'),
    ('Healthcare', 'healthcare'),
    ('Oil / Gas', 'oil-gas'),
    ('Real Estate', 'real-estate'),
    ('Insurance', 'insurance'),
    ('Banking', 'banking'),
    ('Chemicals', 'chemicals'),
    ('Automotive', 'automotive'),
    ('Manufacturing', 'manufacturing'),
    ('Information', 'information'),
    ('Professional / Scientific / Technical Services', 'professional-services'),
    ('Other', 'other'),
]

app = create_app(os.environ.get('FLASK_ENV', 'development'))

with app.app_context():
    added = 0
    for name, slug in SECTORS:
        if not BusinessSector.query.filter_by(slug=slug).first():
            db.session.add(BusinessSector(name=name, slug=slug))
            added += 1
    db.session.commit()
    print(f'Seeded {added} sectors. Total: {BusinessSector.query.count()}')

"""
Sector Seeder
=============
Seeds the business_sectors collection with the canonical list of sectors.
Safe to call multiple times — skips existing slugs.

Usage (called automatically from create_app on startup if collection is empty):
    from app.services.sector_seeder import seed_sectors
    seed_sectors()

Or from the shell:
    python -c "from app import create_app; app=create_app()
    with app.app_context():
        from app.services.sector_seeder import seed_sectors; seed_sectors(force=True)"
"""

from __future__ import annotations

SECTORS = [
    {'slug': 'technology',      'name': 'Technology',               'description': 'Software, hardware, SaaS, AI, and digital services.'},
    {'slug': 'food_beverage',   'name': 'Food & Beverage',          'description': 'Restaurants, packaged food, beverages, and food delivery.'},
    {'slug': 'retail',          'name': 'Retail & E-Commerce',      'description': 'Physical and online retail, consumer goods, and merchandise.'},
    {'slug': 'health_wellness', 'name': 'Health & Wellness',        'description': 'Healthcare services, medical devices, wellness products.'},
    {'slug': 'education',       'name': 'Education & EdTech',       'description': 'Schools, tutoring, online learning, and training platforms.'},
    {'slug': 'finance',         'name': 'Finance & FinTech',        'description': 'Banking, insurance, investing, financial planning, and payments.'},
    {'slug': 'real_estate',     'name': 'Real Estate',              'description': 'Property buying, selling, rental, and management.'},
    {'slug': 'fitness',         'name': 'Fitness & Sports',         'description': 'Gyms, personal training, sports equipment, and athletic coaching.'},
    {'slug': 'consulting',      'name': 'Consulting & Professional Services', 'description': 'Management, IT, legal, accounting, and HR consulting.'},
    {'slug': 'fashion',         'name': 'Fashion & Apparel',        'description': 'Clothing, footwear, accessories, and fashion design.'},
    {'slug': 'beauty',          'name': 'Beauty & Cosmetics',       'description': 'Skincare, haircare, makeup, and personal care products.'},
    {'slug': 'entertainment',   'name': 'Entertainment & Media',    'description': 'Film, music, gaming, streaming, events, and content creation.'},
    {'slug': 'nonprofit',       'name': 'Nonprofit & Social Impact','description': 'Charities, foundations, social enterprises, and advocacy.'},
    {'slug': 'manufacturing',   'name': 'Manufacturing',            'description': 'Product manufacturing, industrial goods, and supply chain.'},
    {'slug': 'construction',    'name': 'Construction & Trades',    'description': 'Building, renovation, plumbing, electrical, and contracting.'},
    {'slug': 'agriculture',     'name': 'Agriculture & Farming',    'description': 'Crop farming, livestock, agri-tech, and food production.'},
    {'slug': 'transportation',  'name': 'Transportation & Logistics','description': 'Freight, delivery, ride-sharing, and supply chain logistics.'},
    {'slug': 'energy',          'name': 'Energy & Utilities',       'description': 'Renewable energy, oil & gas, utilities, and clean tech.'},
    {'slug': 'hospitality',     'name': 'Hospitality & Travel',     'description': 'Hotels, tourism, events, and travel services.'},
    {'slug': 'other',           'name': 'Other',                    'description': 'Businesses that do not fit into a specific category.'},
]


def seed_sectors(force: bool = False) -> int:
    """
    Insert missing sectors. Returns the number of sectors created.
    If force=True, upsert all sectors (updates name/description if slug exists).
    """
    from app.models.business import BusinessSector

    created = 0
    for s in SECTORS:
        existing = BusinessSector.objects(slug=s['slug']).first()
        if existing:
            if force:
                existing.name = s['name']
                existing.description = s['description']
                existing.save()
        else:
            BusinessSector(slug=s['slug'], name=s['name'], description=s['description']).save()
            created += 1

    return created

"""
seed.py — Populate LaunchPad with demo data.

Usage:
    python seed.py
    python seed.py --wipe        # drop existing seed data first

Creates:
  • 50 regular users (all verified), each with 3 businesses:
      - 1 good  (80-95 % complete)   → ~17 visible publicly
      - 1 ok    (35-55 % complete)   → ~17 visible publicly
      - 1 bad   (5-20  % complete)   → ~17 visible publicly
  • 15 investor users with FunderProfiles + randomised investments
"""

import argparse
import random
import sys
import os
from datetime import datetime, timezone, timedelta, date

sys.path.insert(0, os.path.dirname(__file__))

# ── Seed data pools ────────────────────────────────────────────────────────────

FIRST_NAMES = [
    'James', 'Emma', 'Liam', 'Olivia', 'Noah', 'Ava', 'William', 'Sophia',
    'Benjamin', 'Isabella', 'Lucas', 'Mia', 'Henry', 'Charlotte', 'Alexander',
    'Amelia', 'Mason', 'Harper', 'Ethan', 'Evelyn', 'Daniel', 'Abigail',
    'Michael', 'Emily', 'Jacob', 'Elizabeth', 'Logan', 'Mila', 'Jackson',
    'Ella', 'Sebastian', 'Avery', 'Jack', 'Sofia', 'Aiden', 'Camila',
    'Owen', 'Aria', 'Samuel', 'Scarlett', 'Ryan', 'Victoria', 'Nathan',
    'Madison', 'Christian', 'Luna', 'Caleb', 'Grace', 'Dylan', 'Chloe',
]

LAST_NAMES = [
    'Smith', 'Johnson', 'Williams', 'Brown', 'Jones', 'Garcia', 'Miller',
    'Davis', 'Rodriguez', 'Martinez', 'Hernandez', 'Lopez', 'Gonzalez',
    'Wilson', 'Anderson', 'Thomas', 'Taylor', 'Moore', 'Jackson', 'Martin',
    'Lee', 'Perez', 'Thompson', 'White', 'Harris', 'Sanchez', 'Clark',
    'Ramirez', 'Lewis', 'Robinson', 'Walker', 'Young', 'Allen', 'King',
    'Wright', 'Scott', 'Torres', 'Nguyen', 'Hill', 'Flores', 'Green',
    'Adams', 'Nelson', 'Baker', 'Hall', 'Rivera', 'Campbell', 'Mitchell',
    'Carter', 'Roberts',
]

CITIES = [
    ('New York', 'NY'), ('Los Angeles', 'CA'), ('Chicago', 'IL'),
    ('Houston', 'TX'), ('Phoenix', 'AZ'), ('Philadelphia', 'PA'),
    ('San Antonio', 'TX'), ('San Diego', 'CA'), ('Dallas', 'TX'),
    ('San Jose', 'CA'), ('Austin', 'TX'), ('Jacksonville', 'FL'),
    ('Fort Worth', 'TX'), ('Columbus', 'OH'), ('Charlotte', 'NC'),
    ('Indianapolis', 'IN'), ('San Francisco', 'CA'), ('Seattle', 'WA'),
    ('Denver', 'CO'), ('Boston', 'MA'), ('Nashville', 'TN'),
    ('Baltimore', 'MD'), ('Portland', 'OR'), ('Las Vegas', 'NV'),
    ('Atlanta', 'GA'), ('Miami', 'FL'), ('Minneapolis', 'MN'),
    ('Raleigh', 'NC'), ('Tampa', 'FL'), ('New Orleans', 'LA'),
]

SECTORS_DATA = [
    ('Technology', 'technology'),
    ('Healthcare', 'healthcare'),
    ('Finance & Fintech', 'finance_fintech'),
    ('E-Commerce', 'ecommerce'),
    ('Education', 'education'),
    ('Food & Beverage', 'food_beverage'),
    ('Real Estate', 'real_estate'),
    ('Clean Energy', 'clean_energy'),
    ('Entertainment', 'entertainment'),
    ('Retail', 'retail'),
    ('Transportation & Logistics', 'transportation_logistics'),
    ('Agriculture', 'agriculture'),
    ('Manufacturing', 'manufacturing'),
    ('Hospitality & Tourism', 'hospitality_tourism'),
    ('Marketing & Advertising', 'marketing_advertising'),
]

# ── Business name pools per quality ───────────────────────────────────────────

GOOD_BIZ_NAMES = [
    ('NexaFlow Solutions', 'Streamlining enterprise workflows with AI-powered automation.'),
    ('Veritas Health', 'Evidence-based telehealth connecting patients with top specialists.'),
    ('Luminary Capital', 'Smart micro-investing for the next generation of wealth builders.'),
    ('ClearCart Commerce', 'Frictionless B2B e-commerce infrastructure for SMBs.'),
    ('EduSpark Academy', 'Personalised STEM education for K-12 students worldwide.'),
    ('HarvestBridge', 'Farm-to-table supply chain tech reducing food waste by 40%.'),
    ('SolarVault Energy', 'Community solar subscriptions making clean energy accessible.'),
    ('Pinnacle Analytics', 'Real-time business intelligence for mid-market companies.'),
    ('ShiftMed Staffing', 'On-demand healthcare staffing matching hospitals and nurses instantly.'),
    ('Arcadia Living', 'Co-living spaces designed for remote-first professionals.'),
    ('Quantum Freight', 'AI-driven last-mile delivery optimisation platform.'),
    ('TerraGrow Ag', 'Precision farming sensors and analytics for row-crop producers.'),
    ('Flare Studios', 'Independent game development powered by community crowdfunding.'),
    ('NomadPay', 'Cross-border payment rails for freelancers and digital nomads.'),
    ('BioLoop Packaging', 'Compostable packaging made from agricultural by-products.'),
    ('PulseTrack Fitness', 'AI personal trainer app with real-time form correction via camera.'),
    ('CityRoost', 'Short-term furnished apartments for corporate relocation.'),
    ('Meridian Legal', 'Subscription legal services for startups and small businesses.'),
    ('AquaTech Purification', 'IoT water quality monitoring for industrial and municipal use.'),
    ('Crestview Wealth', 'Automated estate planning for families with under $1M in assets.'),
    ('CloudForge DevOps', 'One-click CI/CD pipelines for solo developers and small teams.'),
    ('Velia Cosmetics', 'Clean beauty brand built on zero-waste refillable packaging.'),
    ('DataPilot AI', 'Natural language SQL interface for non-technical business users.'),
    ('Ember Hospitality', 'Boutique hotel management software with revenue optimisation.'),
    ('GreenLoop Apparel', 'Circular fashion marketplace accepting used clothing as currency.'),
    ('Skylark Media', 'Creator economy platform sharing ad revenue directly with fans.'),
    ('IronMind Wellness', 'Mental health app combining CBT exercises with peer support.'),
    ('RoofBridge Realty', 'iBuyer platform for distressed properties in secondary markets.'),
    ('CellarVault Wine', 'Wine investment platform with climate-controlled storage network.'),
    ('TrueRoute Navigation', 'Offline-first mapping for emergency responders.'),
    ('Prism AR', 'Augmented reality product visualisation SDK for e-commerce brands.'),
    ('Strata Insurance', 'Usage-based insurance for gig workers and freelancers.'),
    ('Helix Genomics', 'Direct-to-consumer actionable genetic health reports.'),
    ('BarrelCraft Spirits', 'Craft distillery with subscription tasting club and direct-to-consumer.'),
    ('Orbit Space Tech', 'Small satellite launch coordination and data relay services.'),
    ('Momentum Studios', 'Corporate learning platform with gamified micro-courses.'),
    ('WillowPath HR', 'People analytics helping SMBs reduce turnover by 30%.'),
    ('IceBreaker Events', 'AI-matched professional networking events in 50+ cities.'),
    ('SunTide Solar', 'Rooftop solar financing with zero upfront cost.'),
    ('Halo Security', 'AI-powered SOC-as-a-service for companies without in-house security.'),
    ('Revel POS', 'Cloud POS and inventory platform for independent restaurants.'),
    ('Foundry Capital', 'Revenue-based financing for e-commerce brands doing $1M-$10M ARR.'),
    ('Nimbus Fleet', 'Electric vehicle fleet management for corporate campuses.'),
    ('Zephyr Logistics', 'Temperature-controlled cold chain logistics for biotech samples.'),
    ('Beacon Tutoring', 'On-demand STEM tutors for university students via video chat.'),
    ('Ridgeline Outdoors', 'Subscription gear rental for hikers and backpackers.'),
    ('CrowdBuild Construction', 'Crowdfunded modular affordable housing developments.'),
    ('Waverly Publishing', 'AI-assisted self-publishing platform with distribution to 50+ stores.'),
    ('PixelPerfect Design', 'AI design system for non-designers — logos, ads, decks in seconds.'),
    ('MindBridge Therapy', 'Platform matching therapists with underserved rural communities.'),
]

OK_BIZ_NAMES = [
    ('Morning Grind Coffee', 'Specialty coffee roastery and subscription box.'),
    ('PawPath Pet Care', 'In-home pet sitting and dog walking platform.'),
    ('QuickBooks Tutoring', 'Accounting software training for small business owners.'),
    ('Crafted Market', 'Online marketplace for handmade artisan goods.'),
    ('FreshBite Meal Prep', 'Weekly healthy meal kits for busy professionals.'),
    ('LocalLoop Delivery', 'Same-day delivery connecting local stores and customers.'),
    ('GrowSmart Garden', 'Smart garden kits with automated watering and grow lights.'),
    ('VinylVault Records', 'Curated vintage vinyl subscription club.'),
    ('FlexSpace Coworking', 'Affordable shared office spaces in suburban neighborhoods.'),
    ('BoltFix Auto', 'Mobile auto repair service coming to your driveway.'),
    ('Clean Canvas Laundry', 'On-demand laundry pickup and delivery in metro areas.'),
    ('Trailhead Tourism', 'Small-group adventure tours for weekend travelers.'),
    ('Bloom Florist', 'Subscription flower delivery with locally sourced seasonal bouquets.'),
    ('SkyView Drone', 'Aerial photography and videography for real estate listings.'),
    ('TastyBites Catering', 'Corporate lunch catering with rotating menus.'),
    ('WoodWork Custom', 'Custom furniture and woodworking for residential clients.'),
    ('Digital Nomad Hub', 'Curated resources and community for location-independent workers.'),
    ('SafeGuard Security', 'Residential security camera installation and monitoring.'),
    ('Mindful Minutes', 'Daily mindfulness and meditation newsletter with paid tier.'),
    ('SparkFit Gym', 'Boutique fitness studio focusing on functional strength training.'),
    ('BookNook Library', 'Peer-to-peer book lending network for neighborhoods.'),
    ('GreenThumb Landscaping', 'Eco-friendly residential landscaping and lawn care.'),
    ('Pixel Photo', 'Affordable portrait photography for families and graduates.'),
    ('TidySpace Organising', 'Professional home and office organisation services.'),
    ('SoundWave Music', 'Online instrument lessons for beginner and intermediate students.'),
    ('BrewHub Kombucha', 'Small-batch kombucha brewed with local fruit and herbs.'),
    ('RideAlong Rideshare', 'Carpooling app for commuters in suburban corridors.'),
    ('TechTutor Kids', 'Coding and robotics classes for children ages 6–14.'),
    ('FurEver Rescue', 'Pet adoption platform connecting shelters with forever homes.'),
    ('SnapShelf Inventory', 'Photo-based inventory tracking app for small retailers.'),
    ('Heritage Repairs', 'Shoe and leather goods restoration and repair service.'),
    ('Coastal Surf School', 'Beginner surf lessons and board rental at beach locations.'),
    ('PrintIt Fast', 'Same-day printing for flyers, banners, and business cards.'),
    ('NightOwl Study', 'Online study groups and accountability sessions for students.'),
    ('CleanStep Shoes', 'Sustainable sneaker cleaning kits shipped to your door.'),
    ('HomeHerb Garden', 'DIY herb garden kits for apartment dwellers.'),
    ('Sparky Electric', 'Licensed residential electrical repair and installation.'),
    ('Urban Harvest CSA', 'Community-supported agriculture shares in urban areas.'),
    ('GlowUp Skincare', 'Natural skincare products for teenagers.'),
    ('Taskboard Pro', 'Simple project management tool for freelancers.'),
    ('ChillOut HVAC', 'Affordable HVAC repair and maintenance for homeowners.'),
    ('Ink & Quill Press', 'Custom greeting cards and stationery printed on demand.'),
    ('Silver Screen Reviews', 'Movie review blog with affiliate ticket sales.'),
    ('FitPack Supplements', 'Personalised supplement packs for fitness enthusiasts.'),
    ('KidCode Academy', 'After-school programming club for elementary students.'),
    ('FreshAir Candles', 'Soy candles with aromatherapy blends sold online and at markets.'),
    ('PocketLaw', 'Legal document templates for freelancers and micro-businesses.'),
    ('ArtWall Gallery', 'Online gallery supporting emerging local artists.'),
    ('SwiftClean Pro', 'Residential cleaning service with eco-friendly products.'),
    ('NeighborWatch App', 'Hyperlocal community safety and news app.'),
]

BAD_BIZ_NAMES = [
    ('Stuff & Things Co.', ''),
    ('My Business', ''),
    ('Cool Startup', ''),
    ('Test Venture', ''),
    ('New Idea LLC', ''),
    ('Project Alpha', ''),
    ('Side Hustle Inc.', ''),
    ('Random Business', ''),
    ('TBD Enterprise', ''),
    ('Unnamed Startup', ''),
    ('Budget Business', ''),
    ('Fast Cash LLC', ''),
    ('Big Dreams Co.', ''),
    ('Work In Progress', ''),
    ('Future Plans', ''),
    ('Phase One', ''),
    ('Beta Launch', ''),
    ('Idea Stage', ''),
    ('The Business', ''),
    ('Startup X', ''),
    ('Hustle Hard Inc.', ''),
    ('MVP Corp', ''),
    ('Pre-Launch Ventures', ''),
    ('Something New', ''),
    ('Concept Stage', ''),
    ('Exploratory LLC', ''),
    ('Placeholder Inc.', ''),
    ('Name Pending', ''),
    ('Draft Business', ''),
    ('Generic Startup', ''),
    ('Temp Name Inc.', ''),
    ('First Draft Co.', ''),
    ('Minimum Viable', ''),
    ('Prototype LLC', ''),
    ('Idea Factory', ''),
    ('Business Idea 1', ''),
    ('Not Sure Yet', ''),
    ('Working Title', ''),
    ('Coming Soon Inc.', ''),
    ('Still Planning', ''),
    ('Early Days LLC', ''),
    ('To Be Decided', ''),
    ('My First Biz', ''),
    ('Scratch Pad Inc.', ''),
    ('Rough Concept', ''),
    ('Plan A Ventures', ''),
    ('Step One Corp', ''),
    ('Initial Idea', ''),
    ('Ground Zero LLC', ''),
    ('Thinking Cap Co.', ''),
]

GOOD_STAGES = ['seed', 'series_a', 'series_b', 'growth', 'mature']
OK_STAGES = ['idea', 'validation', 'pre_seed']
BAD_STAGES = ['pre_idea', 'idea']

FUNDER_TYPES = ['angel', 'vc', 'accelerator', 'bank', 'grant_org', 'other']
INVESTMENT_TYPES = ['equity', 'loan', 'grant', 'convertible_note', 'revenue_share']

INVESTOR_ORGS = [
    'Apex Ventures', 'Blue Horizon Capital', 'Catalyst Fund', 'DawnBreak Partners',
    'Elevate VC', 'Frontier Angel Network', 'Genesis Capital', 'Highpoint Investments',
    'Ignition Accelerator', 'Junction Capital', 'Keystone Angels', 'Lumina Fund',
    'Meridian Ventures', 'Nova Capital Group', 'Olympus Growth Fund',
]

# ── Core helpers ───────────────────────────────────────────────────────────────

def rng_bool(p=0.5):
    return random.random() < p


def rng_date_past(years=5):
    days_ago = random.randint(30, years * 365)
    return (datetime.now(timezone.utc) - timedelta(days=days_ago)).date()


def rng_float(lo, hi, decimals=2):
    return round(random.uniform(lo, hi), decimals)


def ensure_sectors(app):
    """Return all BusinessSector objects, creating any that don't exist yet."""
    from app.models.business import BusinessSector
    sectors = []
    for name, slug in SECTORS_DATA:
        s = BusinessSector.objects(slug=slug).first() or BusinessSector.objects(name=name).first()
        if not s:
            try:
                s = BusinessSector(name=name, slug=slug)
                s.save()
            except Exception:
                # Another process may have inserted it between our check and save
                s = BusinessSector.objects(name=name).first() or BusinessSector.objects(slug=slug).first()
        if s:
            sectors.append(s)
    return sectors


# ── Business builders ──────────────────────────────────────────────────────────

def _apply_good(biz, sector):
    city, state = random.choice(CITIES)
    biz.sector = sector
    biz.sub_sector = f'{sector.name} sub-vertical'
    biz.status = random.choice(GOOD_STAGES)
    biz.founding_date = rng_date_past(4)
    biz.legal_structure = random.choice(['llc', 'corporation', 'partnership'])
    biz.tagline = biz.tagline or f'The smarter way to {sector.name.lower()}.'
    biz.description = (
        f'{biz.name} is a {sector.name.lower()} company transforming how businesses '
        f'approach growth and customer engagement. Founded by experienced operators, '
        f'we leverage cutting-edge technology to deliver measurable results.'
    )
    biz.city = city
    biz.state = state
    biz.country = 'United States'
    biz.geographic_scope = random.choice(['regional', 'national', 'international', 'online_only'])
    biz.operates_online = True
    biz.operates_physically = rng_bool(0.4)

    biz.target_demographics = 'Adults 25-45, tech-savvy, mid-to-high income'
    biz.target_psychographics = 'Early adopters, growth-oriented professionals'
    biz.target_age_min = 25
    biz.target_age_max = 45
    biz.target_income_min = 60000
    biz.target_income_max = 200000
    biz.products_services_summary = f'Core {sector.name.lower()} platform with SaaS subscriptions and professional services.'
    biz.primary_product_type = random.choice(['product', 'service', 'both'])

    rev1 = rng_float(200_000, 1_500_000)
    rev3 = rev1 * rng_float(2.5, 5)
    rev5 = rev3 * rng_float(2, 4)
    monthly = rev1 / 12
    biz.startup_costs = rng_float(50_000, 500_000)
    biz.monthly_operating_expenses = monthly * rng_float(0.55, 0.75)
    biz.monthly_revenue_projection = monthly
    biz.annual_revenue_projection = rev1
    biz.revenue_projection_year1 = rev1
    biz.revenue_projection_year3 = rev3
    biz.revenue_projection_year5 = rev5
    biz.break_even_point_months = random.randint(8, 24)
    biz.break_even_revenue = biz.monthly_operating_expenses * 1.1
    biz.funding_received = rng_float(100_000, 2_000_000)
    biz.funding_needed = rng_float(500_000, 5_000_000)
    biz.funding_sources = 'Angel investors, seed round, revenue reinvestment'
    biz.pricing_strategy = random.choice(['Subscription SaaS', 'Tiered pricing', 'Usage-based', 'Per-seat licensing'])
    biz.budget_range = random.choice(['100k_500k', '500k_plus'])

    biz.main_competitors = f'Large incumbents in {sector.name.lower()} and emerging startups.'
    biz.competitive_advantage = 'Proprietary AI engine, superior UX, and 10x faster onboarding.'
    biz.unique_value_proposition = f'The only {sector.name.lower()} platform that combines real-time insights with automated action.'
    biz.market_share_estimate = f'{rng_float(0.5, 3):.1f}% of addressable market'

    biz.marketing_channels = 'SEO, content marketing, LinkedIn outreach, partnerships, paid search'
    biz.marketing_budget_monthly = rng_float(5_000, 50_000)
    biz.brand_keywords = f'innovation, reliability, {sector.name.lower()}, growth, efficiency'
    biz.brand_tone = random.choice(['professional', 'bold', 'friendly', 'innovative'])

    biz.num_employees = random.randint(8, 80)
    biz.num_contractors = random.randint(2, 15)
    biz.hours_of_operation = '9am – 6pm Mon–Fri, 24/7 platform access'
    biz.technology_used = 'AWS, React, Python, MongoDB, Stripe, OpenAI'

    biz.mission_statement = f'Empower {biz.target_demographics.split(",")[0].lower()} with accessible {sector.name.lower()} solutions.'
    biz.vision_statement = f'Become the leading {sector.name.lower()} platform in North America by 2028.'
    biz.goal_year1 = f'Reach ${int(rev1 / 1000)}K ARR and hire 10 full-time employees.'
    biz.goal_year3 = f'Expand to 5 markets and grow ARR to ${int(rev3 / 1000)}K.'
    biz.goal_year5 = f'Series B close, ${ int(rev5 / 1_000_000)}M ARR, 200+ enterprise clients.'
    biz.exit_strategy = random.choice(['Acquisition', 'IPO', 'Merger', 'Strategic sale'])

    biz.equity_pct_available = rng_float(5, 25)
    biz.equity_asking_price = rng_float(500_000, 5_000_000)
    biz.equity_min_price = biz.equity_asking_price * 0.7
    biz.equity_listing_active = rng_bool(0.6)
    biz.equity_ai_valuation_low = biz.equity_asking_price * 0.8
    biz.equity_ai_valuation_high = biz.equity_asking_price * 1.4


def _apply_ok(biz, sector):
    city, state = random.choice(CITIES)
    biz.sector = sector
    biz.status = random.choice(OK_STAGES)
    biz.legal_structure = random.choice(['llc', 'sole_proprietorship', 'partnership'])
    biz.city = city
    biz.state = state
    biz.country = 'United States'
    biz.geographic_scope = random.choice(['local', 'regional', 'online_only'])
    biz.operates_online = rng_bool(0.7)
    biz.operates_physically = rng_bool(0.5)

    biz.target_demographics = 'Local adults seeking quality products and services'
    biz.target_age_min = 20
    biz.target_age_max = 55

    if biz.tagline:
        biz.description = f'{biz.name} — {biz.tagline} We are currently building our presence in the {sector.name.lower()} space.'

    monthly = rng_float(5_000, 80_000)
    biz.monthly_operating_expenses = monthly * 0.8
    biz.monthly_revenue_projection = monthly
    biz.revenue_projection_year1 = monthly * 12
    biz.startup_costs = rng_float(5_000, 100_000)
    biz.funding_needed = rng_float(25_000, 500_000)
    biz.budget_range = random.choice(['10k_50k', '50k_100k', '100k_500k'])

    biz.marketing_channels = random.choice(['Social media, word of mouth', 'Instagram, local ads', 'Email, events'])
    biz.brand_keywords = f'{sector.name.lower()}, quality, local'

    biz.num_employees = random.randint(1, 10)
    biz.hours_of_operation = '9am – 5pm Mon–Fri'

    biz.mission_statement = f'Deliver excellent {sector.name.lower()} experiences to our community.'
    biz.goal_year1 = f'Reach {random.randint(50, 500)} paying customers and break even.'


def _apply_bad(biz, sector):
    biz.sector = sector
    biz.status = random.choice(BAD_STAGES)
    # Minimal info — just a name, maybe a tagline
    if rng_bool(0.3):
        biz.description = 'Just getting started. More details coming soon.'
    if rng_bool(0.2):
        city, state = random.choice(CITIES)
        biz.city = city
        biz.state = state


def build_business(owner, name, tagline, quality, sector, is_public, idx):
    from app.models.business import Business
    from app.models.networking import NetworkingProfile

    biz = Business(owner=owner, name=name, tagline=tagline, is_public=is_public)

    if quality == 'good':
        _apply_good(biz, sector)
    elif quality == 'ok':
        _apply_ok(biz, sector)
    else:
        _apply_bad(biz, sector)

    biz.calculate_completeness()
    biz.save()

    # Create a visible NetworkingProfile for public businesses so they appear
    # in investor discovery (discover_businesses filters on NetworkingProfile.is_visible)
    if is_public:
        existing = NetworkingProfile.objects(business=biz).first()
        if not existing:
            np = NetworkingProfile(
                business=biz,
                display_name=name,
                display_description=biz.tagline or biz.description or '',
                display_sector=True,
                display_location=quality == 'good',
                is_visible=True,
            )
            np.save()

    return biz


# ── Investor builder ───────────────────────────────────────────────────────────

def build_investor(idx, sectors, businesses):
    from app.models.user import User
    from app.models.funder import FunderProfile, FunderInvestment

    first = random.choice(FIRST_NAMES)
    last = random.choice(LAST_NAMES)
    email = f'investor{idx}@demolaunchpad.io'

    user = User.objects(email=email).first()
    if not user:
        user = User(
            email=email,
            first_name=first,
            last_name=last,
            is_funder=True,
            is_verified=True,
        )
        user.set_password('investor123')
        user.save()

    fp = FunderProfile.objects(user=user).first()
    if not fp:
        city, state = random.choice(CITIES)
        ftype = random.choice(FUNDER_TYPES)
        min_inv = random.choice([10_000, 25_000, 50_000, 100_000, 250_000])
        max_inv = min_inv * random.randint(5, 40)
        sector_sample = random.sample([str(s.id) for s in sectors], k=random.randint(2, 5))

        fp = FunderProfile(
            user=user,
            organization_name=INVESTOR_ORGS[idx % len(INVESTOR_ORGS)],
            funder_type=ftype,
            sectors_of_interest=sector_sample,
            min_investment=float(min_inv),
            max_investment=float(max_inv),
            description=(
                f'{INVESTOR_ORGS[idx % len(INVESTOR_ORGS)]} is a {ftype.replace("_", " ")} '
                f'focused on early-to-growth stage companies. We bring capital, connections, '
                f'and operational expertise to our portfolio companies.'
            ),
            location_city=city,
            location_state=state,
            location_country='United States',
            investment_types_offered=random.sample(INVESTMENT_TYPES, k=random.randint(1, 3)),
            is_active=True,
            is_public=True,
        )
        fp.save()

    # Add 2–5 randomised investments in good businesses
    good_targets = [b for b in businesses if b.status in GOOD_STAGES]
    sample_targets = random.sample(good_targets, k=min(random.randint(2, 5), len(good_targets)))
    for biz in sample_targets:
        existing = FunderInvestment.objects(funder=fp, business=biz).first()
        if existing:
            continue
        amount = rng_float(fp.min_investment or 10_000, min(fp.max_investment or 500_000, 2_000_000))
        inv = FunderInvestment(
            funder=fp,
            business=biz,
            investment_type=random.choice(fp.investment_types_offered or ['equity']),
            investment_amount=amount,
            equity_percentage=rng_float(1, 20),
            investment_date=(datetime.now(timezone.utc) - timedelta(days=random.randint(30, 730))).date(),
            status=random.choice(['active', 'active', 'active', 'exited']),
            notes='Demo investment — seeded data.',
        )
        inv.save()

    return user, fp


# ── Main seed function ─────────────────────────────────────────────────────────

def run_seed(wipe=False):
    from app import create_app
    from app.models.user import User
    from app.models.business import Business
    from app.models.funder import FunderProfile, FunderInvestment

    app = create_app()
    with app.app_context():
        if wipe:
            print('[WIPE] Removing existing seed users and their data...')
            seed_emails_biz = [f'user{i}@demolaunchpad.io' for i in range(50)]
            seed_emails_inv = [f'investor{i}@demolaunchpad.io' for i in range(15)]
            for email in seed_emails_biz + seed_emails_inv:
                u = User.objects(email=email).first()
                if u:
                    for biz in Business.objects(owner=u):
                        biz.delete()
                    fp = FunderProfile.objects(user=u).first()
                    if fp:
                        FunderInvestment.objects(funder=fp).delete()
                        fp.delete()
                    u.delete()
            print('[WIPE] Done.')

        print('[SEED] Ensuring sectors exist...')
        sectors = ensure_sectors(app)
        print(f'[SEED] {len(sectors)} sectors ready.')

        # Pre-shuffle name lists so each user gets unique business names
        good_names = GOOD_BIZ_NAMES[:]
        ok_names = OK_BIZ_NAMES[:]
        bad_names = BAD_BIZ_NAMES[:]
        random.shuffle(good_names)
        random.shuffle(ok_names)
        random.shuffle(bad_names)

        # Determine visibility: 1/3 of each quality tier is public
        # 50 businesses per tier → indices 0..16 get is_public=True
        PUBLIC_CUTOFF = 50 // 3  # ~16

        all_businesses = []
        print('[SEED] Creating 50 regular users + 3 businesses each...')
        for i in range(50):
            email = f'user{i}@demolaunchpad.io'
            first = FIRST_NAMES[i % len(FIRST_NAMES)]
            last = LAST_NAMES[i % len(LAST_NAMES)]

            user = User.objects(email=email).first()
            if not user:
                user = User(
                    email=email,
                    first_name=first,
                    last_name=last,
                    is_funder=False,
                    is_verified=True,
                )
                user.set_password('password123')
                user.save()
            else:
                # Ensure verified
                if not user.is_verified:
                    user.is_verified = True
                    user.save()

            sector = random.choice(sectors)

            # Good business
            g_name, g_tagline = good_names[i % len(good_names)]
            g_public = i < PUBLIC_CUTOFF
            g_biz = build_business(user, g_name, g_tagline, 'good', sector, g_public, i)
            all_businesses.append(g_biz)

            # OK business
            o_name, o_tagline = ok_names[i % len(ok_names)]
            o_public = i < PUBLIC_CUTOFF
            sector2 = random.choice(sectors)
            o_biz = build_business(user, o_name, o_tagline, 'ok', sector2, o_public, i)
            all_businesses.append(o_biz)

            # Bad business
            b_name, b_tagline = bad_names[i % len(bad_names)]
            b_public = i < PUBLIC_CUTOFF
            sector3 = random.choice(sectors)
            b_biz = build_business(user, b_name, b_tagline, 'bad', sector3, b_public, i)
            all_businesses.append(b_biz)

            if (i + 1) % 10 == 0:
                print(f'  {i + 1}/50 users done...')

        print('[SEED] Creating 15 investor users...')
        good_businesses = [b for b in all_businesses if b.status in GOOD_STAGES]
        for j in range(15):
            build_investor(j, sectors, good_businesses)
            if (j + 1) % 5 == 0:
                print(f'  {j + 1}/15 investors done...')

        # Summary
        total_biz = Business.objects().count()
        total_users = User.objects(is_funder=False).count()
        total_investors = User.objects(is_funder=True).count()
        public_biz = Business.objects(is_public=True).count()

        print()
        print('=' * 50)
        print(f'  Users (business owners): {total_users}')
        print(f'  Investors (funders):     {total_investors}')
        print(f'  Total businesses:        {total_biz}')
        print(f'  Public (visible) biz:    {public_biz}')
        print(f'  Sectors:                 {len(sectors)}')
        print('=' * 50)
        print('[SEED] Complete! Login with user0@demolaunchpad.io / password123')
        print('                 or    investor0@demolaunchpad.io / investor123')


# ── Entry point ────────────────────────────────────────────────────────────────

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='Seed LaunchPad with demo data')
    parser.add_argument('--wipe', action='store_true', help='Delete existing seed data before seeding')
    args = parser.parse_args()
    run_seed(wipe=args.wipe)

"""
Demo Business Seeder
====================
Creates a fully-populated Business document (+ Products, SWOT) for any sector.
Used to generate realistic sample profiles for the viewing experience.

Usage:
    from app.services.demo_seeder import seed_demo_business
    biz = seed_demo_business(owner=current_user, sector_slug='technology')
    # sector_slug is optional — omit for a random sector
"""

from __future__ import annotations

import random
from datetime import date, datetime, timezone
from typing import Optional

from app.models.business import Business, BusinessSector
from app.models.product import Product
from app.models.planning import SwotAnalysis


# ---------------------------------------------------------------------------
# Templates — one or more per sector slug
# Each template is a dict that maps directly to Business fields.
# 'products' key holds a list of Product dicts (not a Business field).
# 'swot' key holds strengths/weaknesses/opportunities/threats lists.
# ---------------------------------------------------------------------------

DEMO_TEMPLATES: dict[str, list[dict]] = {

    # ── Technology ──────────────────────────────────────────────────────────
    'technology': [
        {
            'name': 'Clarix AI',
            'tagline': 'Smarter customer support, powered by AI.',
            'description': (
                'Clarix AI is a SaaS platform that helps small businesses automate '
                'customer support with conversational AI. Our no-code chatbot builder '
                'integrates with Shopify, WooCommerce, and custom websites in under '
                '10 minutes, reducing support tickets by an average of 60%.'
            ),
            'founding_date': date(2023, 3, 15),
            'legal_structure': 'llc',
            'status': 'launched',
            'sub_sector': 'SaaS / Conversational AI',
            'city': 'Austin', 'state': 'TX', 'country': 'USA',
            'geographic_scope': 'national',
            'operates_online': True, 'operates_physically': False,
            'target_demographics': (
                'SMB owners (10–200 employees) in e-commerce and retail who '
                'struggle with high ticket volume and limited support staff.'
            ),
            'target_psychographics': (
                'Tech-forward operators who value automation, move fast, and '
                'are frustrated by expensive enterprise solutions.'
            ),
            'target_age_min': 28, 'target_age_max': 55,
            'target_income_min': 80000, 'target_income_max': 500000,
            'target_gender': 'All',
            'target_location_description': 'United States and Canada',
            'products_services_summary': (
                'Subscription-based AI chatbot platform with monthly/annual tiers: '
                'Starter ($49/mo), Growth ($149/mo), Scale ($399/mo). '
                'Custom enterprise plans available above 10k tickets/month.'
            ),
            'primary_product_type': 'service',
            'startup_costs': 85000.0,
            'monthly_operating_expenses': 22000.0,
            'monthly_revenue_projection': 38000.0,
            'annual_revenue_projection': 456000.0,
            'revenue_projection_year1': 456000.0,
            'revenue_projection_year3': 1200000.0,
            'revenue_projection_year5': 3500000.0,
            'break_even_point_months': 9,
            'break_even_revenue': 24000.0,
            'funding_received': 50000.0,
            'funding_needed': 250000.0,
            'funding_sources': 'Founders + friends-and-family seed round',
            'pricing_strategy': 'Tiered SaaS subscription with freemium entry point',
            'budget_range': '50k_100k',
            'main_competitors': 'Intercom, Drift, Tidio, Freshdesk',
            'competitive_advantage': (
                'Fastest no-code setup on the market; deep Shopify integration; '
                'pricing designed for SMBs rather than enterprise.'
            ),
            'unique_value_proposition': (
                'Launch an AI-powered support agent in 10 minutes — no engineers needed.'
            ),
            'market_share_estimate': '< 1% of $8B SMB customer support software market',
            'marketing_channels': 'Content SEO, ProductHunt launches, LinkedIn ads, partner referrals',
            'marketing_budget_monthly': 3800.0,
            'brand_keywords': 'fast, simple, intelligent, affordable, no-code',
            'brand_colors': '#1A56DB, #F3F4F6, #111928',
            'brand_tone': 'Friendly, confident, jargon-free',
            'social_media_linkedin': '@clarixai',
            'social_media_twitter': '@clarix_ai',
            'num_employees': 6, 'num_contractors': 4,
            'hours_of_operation': '24/7 (async team)',
            'key_suppliers': 'AWS, OpenAI API, Stripe, Twilio',
            'production_process': (
                'Agile 2-week sprints; feature flags for gradual rollout; '
                'automated CI/CD via GitHub Actions.'
            ),
            'technology_used': 'Python/FastAPI backend, React frontend, PostgreSQL, Redis, AWS ECS',
            'mission_statement': (
                'Make world-class customer support accessible to every small business.'
            ),
            'vision_statement': (
                'A world where no customer waits more than seconds for a helpful answer.'
            ),
            'goal_year1': 'Reach 500 paying customers and $450k ARR',
            'goal_year3': 'Expand to 5,000 customers; launch voice AI module; raise Series A',
            'goal_year5': 'IPO-ready at $10M ARR with international coverage',
            'exit_strategy': 'Strategic acquisition by CRM or e-commerce platform (e.g. HubSpot, Shopify)',
            'is_public': True,
            'products': [
                {
                    'name': 'Starter Plan', 'type': 'service',
                    'category': 'SaaS Subscription',
                    'description': 'Up to 500 AI-handled tickets/month. 1 chatbot widget.',
                    'cost_to_produce': 8.0, 'price_to_charge': 49.0, 'estimated_monthly_sales': 200,
                },
                {
                    'name': 'Growth Plan', 'type': 'service',
                    'category': 'SaaS Subscription',
                    'description': 'Up to 3,000 tickets/month. 5 widgets. Analytics dashboard.',
                    'cost_to_produce': 22.0, 'price_to_charge': 149.0, 'estimated_monthly_sales': 80,
                },
                {
                    'name': 'Scale Plan', 'type': 'service',
                    'category': 'SaaS Subscription',
                    'description': 'Unlimited tickets. Unlimited widgets. Priority support + API access.',
                    'cost_to_produce': 60.0, 'price_to_charge': 399.0, 'estimated_monthly_sales': 25,
                },
            ],
            'swot': {
                'strengths': [
                    'Fast time-to-value — customers see ROI in first week',
                    'Deep e-commerce integrations competitors lack',
                    'Lean burn rate; profitable at current growth trajectory',
                ],
                'weaknesses': [
                    'Small team limits enterprise sales motion',
                    'Brand awareness low outside US tech circles',
                    'Dependent on third-party LLM costs (OpenAI)',
                ],
                'opportunities': [
                    'SMB AI adoption still early — huge greenfield',
                    'WhatsApp and SMS support channels largely untapped',
                    'EU expansion: GDPR-compliant version would unlock market',
                ],
                'threats': [
                    'OpenAI/Google offering native support tools directly',
                    'Price war with well-funded competitors (Intercom raised $125M)',
                    'LLM cost volatility could squeeze margins',
                ],
            },
        },
        {
            'name': 'MapStack',
            'tagline': 'No-code geospatial analytics for operations teams.',
            'description': (
                'MapStack lets logistics, field service, and real estate teams '
                'build custom map dashboards without a data scientist. Drag-and-drop '
                'layers, live GPS feeds, and territory management in one platform.'
            ),
            'founding_date': date(2022, 8, 1),
            'legal_structure': 'llc',
            'status': 'growing',
            'sub_sector': 'Geospatial SaaS',
            'city': 'Denver', 'state': 'CO', 'country': 'USA',
            'geographic_scope': 'national',
            'operates_online': True, 'operates_physically': False,
            'target_demographics': 'Operations directors and logistics managers at mid-size companies',
            'target_age_min': 30, 'target_age_max': 55,
            'target_income_min': 90000, 'target_income_max': 200000,
            'target_gender': 'All',
            'products_services_summary': 'SaaS geospatial analytics platform, $199–$999/month per workspace.',
            'primary_product_type': 'service',
            'startup_costs': 120000.0,
            'monthly_operating_expenses': 45000.0,
            'monthly_revenue_projection': 85000.0,
            'annual_revenue_projection': 1020000.0,
            'revenue_projection_year1': 1020000.0,
            'revenue_projection_year3': 3200000.0,
            'revenue_projection_year5': 8000000.0,
            'break_even_point_months': 7,
            'funding_received': 500000.0,
            'funding_needed': 1500000.0,
            'funding_sources': 'Angel round closed 2023',
            'pricing_strategy': 'Per-workspace subscription; volume discounts for 5+ seats',
            'budget_range': '100k_500k',
            'main_competitors': 'ESRI ArcGIS, Mapbox, Carto',
            'competitive_advantage': 'No-code interface vs. heavy GIS tools; 10x cheaper than ESRI',
            'unique_value_proposition': 'Enterprise-grade mapping without the enterprise price or IT team.',
            'marketing_channels': 'LinkedIn ads, logistics trade shows, cold outbound',
            'marketing_budget_monthly': 8500.0,
            'brand_keywords': 'precision, clarity, operational, powerful, accessible',
            'brand_tone': 'Professional, data-driven, straightforward',
            'num_employees': 14, 'num_contractors': 6,
            'hours_of_operation': 'Mon–Fri 8am–6pm MT',
            'technology_used': 'React, Mapbox GL JS, PostGIS, Node.js, AWS',
            'mission_statement': 'Give every operations team the map intelligence they need to move faster.',
            'vision_statement': 'Become the default geospatial layer for mid-market operations.',
            'goal_year1': 'Hit $1M ARR and 150 active workspaces',
            'goal_year3': 'Launch construction and utilities verticals; $3M ARR',
            'goal_year5': 'Raise Series B; expand internationally',
            'exit_strategy': 'Acquisition by Salesforce, ServiceNow, or GIS incumbent',
            'is_public': True,
            'products': [
                {
                    'name': 'Team Plan', 'type': 'service', 'category': 'SaaS',
                    'description': '5 users, 10 map layers, live GPS feed.',
                    'cost_to_produce': 35.0, 'price_to_charge': 199.0, 'estimated_monthly_sales': 120,
                },
                {
                    'name': 'Business Plan', 'type': 'service', 'category': 'SaaS',
                    'description': '25 users, unlimited layers, territory mgmt, API access.',
                    'cost_to_produce': 110.0, 'price_to_charge': 599.0, 'estimated_monthly_sales': 55,
                },
            ],
            'swot': {
                'strengths': ['Strong product-market fit in logistics', 'Low churn (<3%/month)', 'Profitable unit economics'],
                'weaknesses': ['Sales cycle 60-90 days for mid-market', 'Limited brand recognition'],
                'opportunities': ['Same-day delivery boom driving route optimization demand', 'International expansion'],
                'threats': ['Google Maps Platform expanding features', 'Recession could freeze ops budgets'],
            },
        },
    ],

    # ── Food & Beverage ──────────────────────────────────────────────────────
    'food_beverage': [
        {
            'name': 'Grove Cold Press',
            'tagline': 'Organic cold-pressed juice, delivered fresh.',
            'description': (
                'Grove Cold Press sources organic produce from local farms and '
                'delivers HPP-pasteurized cold-pressed juices to subscribers '
                'across the Southeast. Our 3-day-fresh guarantee and zero '
                'preservative formula sets us apart from grocery shelf juices.'
            ),
            'founding_date': date(2022, 5, 1),
            'legal_structure': 'llc',
            'status': 'launched',
            'sub_sector': 'Beverage / Direct-to-Consumer',
            'city': 'Atlanta', 'state': 'GA', 'country': 'USA',
            'geographic_scope': 'regional',
            'operates_online': True, 'operates_physically': True,
            'target_demographics': 'Health-conscious adults 25–45, urban/suburban, dual-income households',
            'target_psychographics': 'Wellness-oriented; willing to pay premium for clean ingredients; values local sourcing',
            'target_age_min': 25, 'target_age_max': 45,
            'target_income_min': 65000, 'target_income_max': 180000,
            'target_gender': 'Female-skewing (65/35)',
            'target_location_description': 'Atlanta metro, Savannah, Charlotte',
            'products_services_summary': (
                '12-bottle weekly subscription ($89), 6-bottle flex ($52), '
                'and a 3-day cleanse pack ($99). All USDA Organic certified.'
            ),
            'primary_product_type': 'product',
            'startup_costs': 62000.0,
            'monthly_operating_expenses': 18500.0,
            'monthly_revenue_projection': 28000.0,
            'annual_revenue_projection': 336000.0,
            'revenue_projection_year1': 336000.0,
            'revenue_projection_year3': 900000.0,
            'revenue_projection_year5': 2200000.0,
            'break_even_point_months': 11,
            'break_even_revenue': 20000.0,
            'funding_received': 30000.0,
            'funding_needed': 120000.0,
            'funding_sources': 'SBA microloan + personal savings',
            'pricing_strategy': 'Premium subscription with loyalty discount after 3 months',
            'budget_range': '50k_100k',
            'main_competitors': 'Pressed Juicery, Suja, local farmers-market vendors',
            'competitive_advantage': 'Local farm network means fresher produce at lower ingredient cost',
            'unique_value_proposition': 'The freshest cold-press in the Southeast — guaranteed within 72 hours of bottling.',
            'marketing_channels': 'Instagram, farmers markets, gym partnerships, influencer gifting',
            'marketing_budget_monthly': 2200.0,
            'brand_keywords': 'organic, fresh, local, clean, vibrant',
            'brand_colors': '#4A7C59, #F5E6C8, #FFFFFF',
            'brand_tone': 'Warm, earthy, honest',
            'social_media_instagram': '@grovecoldpress',
            'social_media_facebook': '/grovecoldpress',
            'num_employees': 5, 'num_contractors': 2,
            'hours_of_operation': 'Mon–Sat 6am–3pm (production); deliveries Tue/Thu/Sat',
            'key_suppliers': 'Riverview Organics (produce), Berlin Packaging (bottles), UPS refrigerated logistics',
            'production_process': 'Cold-press in HACCP kitchen, HPP pasteurization at partner facility, same-day cold-chain dispatch',
            'technology_used': 'Shopify subscriptions, Route logistics, Klaviyo email',
            'mission_statement': 'Nourish communities with honest, locally-sourced nutrition.',
            'vision_statement': 'Fresh cold-press in every fridge across the South.',
            'goal_year1': 'Reach 600 active subscribers and $300k revenue',
            'goal_year3': 'Launch in 5 cities; wholesale channel in Whole Foods regional',
            'goal_year5': 'National DTC footprint; $2M+ revenue',
            'exit_strategy': 'Acquisition by national wellness brand or private equity roll-up',
            'is_public': True,
            'products': [
                {'name': '12-Bottle Weekly Box', 'type': 'product', 'category': 'Subscription',
                 'description': 'Curated 12-bottle weekly cold-press subscription.',
                 'cost_to_produce': 38.0, 'price_to_charge': 89.0, 'estimated_monthly_sales': 210},
                {'name': '3-Day Cleanse Pack', 'type': 'product', 'category': 'Cleanse',
                 'description': '18 bottles (6/day x 3 days) cold-press cleanse program.',
                 'cost_to_produce': 42.0, 'price_to_charge': 99.0, 'estimated_monthly_sales': 80},
                {'name': '6-Bottle Flex Pack', 'type': 'product', 'category': 'One-time',
                 'description': 'Flex 6-bottle pack, no subscription required.',
                 'cost_to_produce': 20.0, 'price_to_charge': 52.0, 'estimated_monthly_sales': 120},
            ],
            'swot': {
                'strengths': ['Strong repeat purchase rate (68%)', 'Local farm sourcing = fresher + cheaper input', 'High Instagram engagement'],
                'weaknesses': ['Cold-chain logistics expensive; margin sensitive to fuel prices', 'Limited geographic reach today'],
                'opportunities': ['Corporate wellness programs are booming', 'Whole Foods regional buyer expressed interest'],
                'threats': ['National brands entering DTC space', 'Organic produce price volatility'],
            },
        },
        {
            'name': 'Saltblock Ramen',
            'tagline': 'Craft ramen rooted in Southern flavors.',
            'description': (
                'Saltblock Ramen is a fast-casual restaurant serving Japanese-Southern '
                'fusion ramen in Nashville. Our signature broth takes 18 hours and '
                'incorporates smoked pork neck, miso, and Tennessee whiskey. '
                'Dine-in, takeout, and a growing catering arm.'
            ),
            'founding_date': date(2021, 11, 1),
            'legal_structure': 'llc',
            'status': 'growing',
            'sub_sector': 'Fast Casual / Restaurant',
            'city': 'Nashville', 'state': 'TN', 'country': 'USA',
            'geographic_scope': 'local',
            'operates_online': True, 'operates_physically': True,
            'target_demographics': 'Foodies, young professionals, tourists visiting Nashville',
            'target_age_min': 22, 'target_age_max': 45,
            'target_income_min': 45000, 'target_income_max': 150000,
            'target_gender': 'All',
            'products_services_summary': 'Dine-in ramen bowls ($14–22), catering packages ($28/head), seasonal specials.',
            'primary_product_type': 'both',
            'startup_costs': 185000.0,
            'monthly_operating_expenses': 52000.0,
            'monthly_revenue_projection': 78000.0,
            'annual_revenue_projection': 936000.0,
            'revenue_projection_year1': 936000.0,
            'revenue_projection_year3': 2400000.0,
            'revenue_projection_year5': 5500000.0,
            'break_even_point_months': 14,
            'break_even_revenue': 58000.0,
            'funding_received': 100000.0,
            'funding_needed': 300000.0,
            'funding_sources': 'SBA 7(a) loan + investor partner',
            'pricing_strategy': 'Value-premium: better quality than chains at approachable prices',
            'budget_range': '100k_500k',
            'main_competitors': 'Otaku Ramen, Jinya Ramen Bar, local Japanese restaurants',
            'competitive_advantage': 'Unique Southern fusion identity; cult following on TikTok',
            'unique_value_proposition': 'The only ramen joint in Nashville that tastes like home.',
            'marketing_channels': 'TikTok food content, Yelp, Google Maps, local food influencers',
            'marketing_budget_monthly': 3500.0,
            'brand_keywords': 'comfort, craft, bold, southern, authentic',
            'brand_colors': '#C0392B, #2C3E50, #F9E4B7',
            'brand_tone': 'Warm, bold, story-driven',
            'social_media_instagram': '@saltblockramen',
            'social_media_tiktok': '@saltblockramen',
            'num_employees': 18, 'num_contractors': 3,
            'hours_of_operation': 'Tue–Sun 11am–10pm',
            'key_suppliers': 'Tennessee pork co-op, local miso producer, Sun Noodle Co.',
            'production_process': '18-hour broth prep, fresh-daily noodles, made-to-order assembly',
            'technology_used': 'Toast POS, Yelp Reservations, DoorDash/Uber Eats integration',
            'mission_statement': 'Serve food that feels like a warm hug from two cultures.',
            'vision_statement': 'Expand Saltblock across the South, keeping every bowl local.',
            'goal_year1': 'Reach $900k revenue; open catering division',
            'goal_year3': 'Second Nashville location + Memphis opening',
            'goal_year5': 'Franchise model in Southeast cities',
            'exit_strategy': 'Franchise roll-out or acquisition by restaurant group',
            'is_public': True,
            'products': [
                {'name': 'Signature Smoked Pork Bowl', 'type': 'product', 'category': 'Ramen',
                 'description': '18-hour smoked pork broth, chashu, soft egg, bamboo shoots.',
                 'cost_to_produce': 6.50, 'price_to_charge': 17.0, 'estimated_monthly_sales': 1800},
                {'name': 'Catering Package (per head)', 'type': 'service', 'category': 'Catering',
                 'description': 'Full ramen bar setup for 20–200 guests.',
                 'cost_to_produce': 12.0, 'price_to_charge': 28.0, 'estimated_monthly_sales': 200},
            ],
            'swot': {
                'strengths': ['Strong brand identity', 'TikTok virality driving foot traffic', 'High catering margin'],
                'weaknesses': ['Labor-intensive menu limits throughput', 'Single location risk'],
                'opportunities': ['Nashville tourism still growing', 'Ghost kitchen for delivery-only revenue'],
                'threats': ['Rising food costs', 'Staffing challenges in hospitality market'],
            },
        },
    ],

    # ── Retail ──────────────────────────────────────────────────────────────
    'retail': [
        {
            'name': 'Foundry Supply Co.',
            'tagline': 'Everyday carry gear built to last a lifetime.',
            'description': (
                'Foundry Supply Co. designs and sells premium everyday carry '
                'accessories — wallets, bags, and phone cases — made from '
                'full-grain leather and recycled aluminum. All products are '
                'manufactured in Detroit and come with a lifetime warranty.'
            ),
            'founding_date': date(2021, 2, 14),
            'legal_structure': 'llc',
            'status': 'growing',
            'sub_sector': 'Accessories / EDC / DTC',
            'city': 'Detroit', 'state': 'MI', 'country': 'USA',
            'geographic_scope': 'national',
            'operates_online': True, 'operates_physically': False,
            'target_demographics': 'Men 25–45, urban professionals, gear enthusiasts',
            'target_psychographics': 'Values quality over quantity; dislikes fast fashion; willing to pay for craftsmanship',
            'target_age_min': 25, 'target_age_max': 45,
            'target_income_min': 60000, 'target_income_max': 200000,
            'target_gender': 'Male-skewing (80/20)',
            'target_location_description': 'United States (national DTC)',
            'products_services_summary': 'Leather wallets ($95–145), canvas bags ($175–265), phone cases ($55–75). Lifetime warranty on all.',
            'primary_product_type': 'product',
            'startup_costs': 75000.0,
            'monthly_operating_expenses': 24000.0,
            'monthly_revenue_projection': 52000.0,
            'annual_revenue_projection': 624000.0,
            'revenue_projection_year1': 624000.0,
            'revenue_projection_year3': 1500000.0,
            'revenue_projection_year5': 3200000.0,
            'break_even_point_months': 8,
            'break_even_revenue': 26000.0,
            'funding_received': 40000.0,
            'funding_needed': 150000.0,
            'funding_sources': 'Kickstarter campaign + founder savings',
            'pricing_strategy': 'Premium pricing, zero discounting policy; value anchored on lifetime warranty',
            'budget_range': '50k_100k',
            'main_competitors': 'Saddleback Leather, Bellroy, Dango Products',
            'competitive_advantage': 'US manufacturing + lifetime warranty in a category dominated by imports',
            'unique_value_proposition': 'Buy once. Use forever. Made in Detroit.',
            'marketing_channels': 'YouTube reviews, Reddit EDC community, email list, Google Shopping',
            'marketing_budget_monthly': 5200.0,
            'brand_keywords': 'rugged, honest, lifetime, American-made, minimal',
            'brand_colors': '#3B2314, #C0A882, #F5F5F0',
            'brand_tone': 'Confident, direct, no-BS',
            'social_media_instagram': '@foundrysupplyco',
            'social_media_twitter': '@foundrysupply',
            'num_employees': 8, 'num_contractors': 5,
            'hours_of_operation': 'Mon–Fri 9am–5pm ET',
            'key_suppliers': 'Wickett & Craig leather, Detroit Aluminum Works, YKK zippers',
            'production_process': 'In-house cutting and stitching in Detroit workshop; quality check per unit',
            'technology_used': 'Shopify, Klaviyo, Gorgias (support), ShipBob (3PL)',
            'mission_statement': 'Make products so good your grandkids can use them.',
            'vision_statement': 'Restore faith in durable, American-made consumer goods.',
            'goal_year1': 'Cross $600k revenue; launch bag line',
            'goal_year3': 'Enter wholesale with 50 independent retailers; $1.5M revenue',
            'goal_year5': 'Open flagship Detroit workshop-store; $3M+ revenue',
            'exit_strategy': 'Lifestyle brand acquisition by larger accessories company',
            'is_public': True,
            'products': [
                {'name': 'Slim Bifold Wallet', 'type': 'product', 'category': 'Wallets',
                 'description': '4-card slim full-grain leather bifold. Lifetime warranty.',
                 'cost_to_produce': 28.0, 'price_to_charge': 95.0, 'estimated_monthly_sales': 280},
                {'name': 'Canvas Field Bag', 'type': 'product', 'category': 'Bags',
                 'description': '16L waxed canvas shoulder bag with leather trim.',
                 'cost_to_produce': 72.0, 'price_to_charge': 215.0, 'estimated_monthly_sales': 95},
                {'name': 'Aluminum Phone Case', 'type': 'product', 'category': 'Phone Cases',
                 'description': 'Recycled aluminum shell, matte finish, MagSafe compatible.',
                 'cost_to_produce': 18.0, 'price_to_charge': 65.0, 'estimated_monthly_sales': 160},
            ],
            'swot': {
                'strengths': ['Cult-like customer loyalty', 'Lifetime warranty drives word-of-mouth', 'Strong SEO from YouTube reviews'],
                'weaknesses': ['High cost of US manufacturing limits margin', 'Slow to launch new SKUs'],
                'opportunities': ['"Buy American" sentiment growing', 'Corporate gifting market untapped'],
                'threats': ['Inflation increasing leather costs', 'Amazon knock-offs undercutting on price'],
            },
        },
    ],

    # ── Health & Wellness ────────────────────────────────────────────────────
    'health_wellness': [
        {
            'name': 'Kinetic Health Studio',
            'tagline': 'Physical therapy that meets you where you are.',
            'description': (
                'Kinetic Health Studio offers concierge physical therapy and '
                'movement coaching, in-clinic and via telehealth. We specialize '
                'in post-surgical recovery, chronic pain management, and '
                'performance optimization for athletes and desk workers alike.'
            ),
            'founding_date': date(2020, 9, 1),
            'legal_structure': 'llc',
            'status': 'growing',
            'sub_sector': 'Physical Therapy / Telehealth',
            'city': 'Portland', 'state': 'OR', 'country': 'USA',
            'geographic_scope': 'regional',
            'operates_online': True, 'operates_physically': True,
            'target_demographics': 'Adults 30–65 with chronic pain, post-op recovery needs, or athletic performance goals',
            'target_psychographics': 'Proactive about health; frustrated with insurance-driven 10-min PT sessions; values personalized care',
            'target_age_min': 28, 'target_age_max': 65,
            'target_income_min': 70000, 'target_income_max': 250000,
            'target_gender': 'All',
            'target_location_description': 'Portland metro + national telehealth',
            'products_services_summary': 'In-clinic PT ($185/session), telehealth PT ($125/session), 8-session recovery programs ($999), corporate wellness partnerships.',
            'primary_product_type': 'service',
            'startup_costs': 95000.0,
            'monthly_operating_expenses': 32000.0,
            'monthly_revenue_projection': 58000.0,
            'annual_revenue_projection': 696000.0,
            'revenue_projection_year1': 696000.0,
            'revenue_projection_year3': 1400000.0,
            'revenue_projection_year5': 2800000.0,
            'break_even_point_months': 10,
            'break_even_revenue': 35000.0,
            'funding_received': 60000.0,
            'funding_needed': 200000.0,
            'funding_sources': 'SBA loan + personal investment',
            'pricing_strategy': 'Cash-pay premium model; no insurance billing; transparent flat rates',
            'budget_range': '50k_100k',
            'main_competitors': 'Athletico, ATI Physical Therapy, StretchLab, local independent PTs',
            'competitive_advantage': '1-hour sessions vs. industry-standard 20-min; cash-pay eliminates insurance overhead',
            'unique_value_proposition': 'Real PT, real time. No insurance games, no rushed visits.',
            'marketing_channels': 'Google Ads (local), doctor referral network, Instagram, corporate HR outreach',
            'marketing_budget_monthly': 4500.0,
            'brand_keywords': 'movement, recovery, strength, personalized, evidence-based',
            'brand_colors': '#2D6A4F, #95D5B2, #F8F9FA',
            'brand_tone': 'Calm, expert, empathetic',
            'social_media_instagram': '@kinetichealth_pdx',
            'social_media_linkedin': '@kineticHealthStudio',
            'num_employees': 7, 'num_contractors': 3,
            'hours_of_operation': 'Mon–Sat 7am–7pm; telehealth 7am–9pm',
            'key_suppliers': 'Theraband, Biofreeze, Mindbody booking software, Doxy.me telehealth',
            'production_process': 'Initial eval → custom 6-week plan → biweekly check-ins → outcomes measurement',
            'technology_used': 'Mindbody, Jane App (EMR), Doxy.me, Stripe',
            'mission_statement': 'Help every person move without pain and perform at their best.',
            'vision_statement': 'Become the most trusted PT practice in the Pacific Northwest.',
            'goal_year1': 'Reach 280 active clients/month; launch corporate program',
            'goal_year3': 'Open second Portland location; $1.4M revenue',
            'goal_year5': 'Regional PT group with 5 locations; franchise model',
            'exit_strategy': 'Acquire and merge with complementary wellness practices; sell to regional health system',
            'is_public': True,
            'products': [
                {'name': 'Initial Evaluation', 'type': 'service', 'category': 'Physical Therapy',
                 'description': '90-minute full-body movement assessment + customized treatment plan.',
                 'cost_to_produce': 45.0, 'price_to_charge': 225.0, 'estimated_monthly_sales': 60},
                {'name': 'Follow-Up Session (In-Clinic)', 'type': 'service', 'category': 'Physical Therapy',
                 'description': '60-minute hands-on PT session.',
                 'cost_to_produce': 55.0, 'price_to_charge': 185.0, 'estimated_monthly_sales': 180},
                {'name': '8-Session Recovery Program', 'type': 'service', 'category': 'Program',
                 'description': 'Structured 8-week recovery protocol, telehealth or in-clinic.',
                 'cost_to_produce': 350.0, 'price_to_charge': 999.0, 'estimated_monthly_sales': 25},
            ],
            'swot': {
                'strengths': ['95% patient satisfaction rate', 'Strong doctor referral pipeline', 'Telehealth opens national reach'],
                'weaknesses': ['Cash-pay model excludes some demographics', 'PT shortage makes hiring difficult'],
                'opportunities': ['Corporate wellness spending up post-COVID', 'Oregon aging population growing'],
                'threats': ['Insurance-based competitors subsidized pricing', 'PT licensure regulations vary by state for telehealth'],
            },
        },
    ],

    # ── Education ────────────────────────────────────────────────────────────
    'education': [
        {
            'name': 'Pathwright Academy',
            'tagline': 'Self-paced coding bootcamps that fit real life.',
            'description': (
                'Pathwright Academy offers async-first software engineering '
                'bootcamps for career changers. Students learn full-stack web '
                'development at their own pace with live weekly mentor sessions '
                'and a job guarantee: land a role in 6 months or full refund.'
            ),
            'founding_date': date(2022, 1, 10),
            'legal_structure': 'llc',
            'status': 'launched',
            'sub_sector': 'EdTech / Coding Bootcamp',
            'city': 'Remote', 'state': 'CA', 'country': 'USA',
            'geographic_scope': 'national',
            'operates_online': True, 'operates_physically': False,
            'target_demographics': 'Career changers 24–40 seeking tech jobs; often working adults with families',
            'target_psychographics': 'Self-motivated; intimidated by in-person bootcamps; values flexibility and ROI',
            'target_age_min': 22, 'target_age_max': 45,
            'target_income_min': 35000, 'target_income_max': 80000,
            'target_gender': 'All',
            'target_location_description': 'United States (English-speaking)',
            'products_services_summary': (
                'Full-Stack Web Dev Program ($7,500 upfront or $199/mo income-share). '
                'Data Analytics track ($5,500). Career coaching add-on ($999).'
            ),
            'primary_product_type': 'service',
            'startup_costs': 55000.0,
            'monthly_operating_expenses': 28000.0,
            'monthly_revenue_projection': 48000.0,
            'annual_revenue_projection': 576000.0,
            'revenue_projection_year1': 576000.0,
            'revenue_projection_year3': 1800000.0,
            'revenue_projection_year5': 4500000.0,
            'break_even_point_months': 8,
            'break_even_revenue': 30000.0,
            'funding_received': 25000.0,
            'funding_needed': 200000.0,
            'funding_sources': 'ISA facility (income-share agreement) + founder capital',
            'pricing_strategy': 'Upfront discount + income-share option (no money until hired)',
            'budget_range': '10k_50k',
            'main_competitors': 'General Assembly, Fullstack Academy, Springboard, self-paced Udemy',
            'competitive_advantage': 'Fully async + live mentorship hybrid; job guarantee removes risk',
            'unique_value_proposition': 'Learn to code without quitting your job. Guaranteed.',
            'marketing_channels': 'SEO blog, Reddit, YouTube, Career Karma, paid search',
            'marketing_budget_monthly': 6000.0,
            'brand_keywords': 'flexible, proven, career-focused, supportive, no-risk',
            'brand_colors': '#3730A3, #EEF2FF, #1F2937',
            'brand_tone': 'Encouraging, honest, results-focused',
            'social_media_instagram': '@pathwright',
            'social_media_linkedin': '@pathwrightacademy',
            'num_employees': 9, 'num_contractors': 12,
            'hours_of_operation': 'Async content 24/7; live sessions Mon/Wed/Fri 6–8pm ET',
            'key_suppliers': 'Teachable (LMS), GitHub, Notion, Loom, Calendly',
            'production_process': 'Curriculum → video production → mentor matching → biweekly cohort check-ins',
            'technology_used': 'Teachable, Slack, Notion, Zoom, GitHub, VS Code',
            'mission_statement': 'Make high-quality software education accessible to anyone, anywhere.',
            'vision_statement': 'Train 10,000 career changers into tech roles by 2030.',
            'goal_year1': 'Graduate 100 students; 80% job placement rate',
            'goal_year3': 'Launch 3 tracks; $1.8M revenue; partner with 50 hiring companies',
            'goal_year5': 'Accreditation; GI Bill eligible; international cohorts',
            'exit_strategy': 'Acquisition by workforce development platform or large edtech company',
            'is_public': True,
            'products': [
                {'name': 'Full-Stack Web Dev Program', 'type': 'service', 'category': 'Bootcamp',
                 'description': '6-month async full-stack bootcamp. Job guarantee.',
                 'cost_to_produce': 1800.0, 'price_to_charge': 7500.0, 'estimated_monthly_sales': 8},
                {'name': 'Data Analytics Track', 'type': 'service', 'category': 'Bootcamp',
                 'description': '4-month data analytics program (Python, SQL, Tableau).',
                 'cost_to_produce': 1200.0, 'price_to_charge': 5500.0, 'estimated_monthly_sales': 5},
                {'name': 'Career Coaching Add-On', 'type': 'service', 'category': 'Coaching',
                 'description': '8 x 1-hour career coaching sessions + resume review.',
                 'cost_to_produce': 250.0, 'price_to_charge': 999.0, 'estimated_monthly_sales': 12},
            ],
            'swot': {
                'strengths': ['Job guarantee differentiates from every competitor', 'Async model scales without proportional headcount'],
                'weaknesses': ['Brand awareness low vs. General Assembly', 'ISA model requires upfront capital'],
                'opportunities': ['Tech hiring recovering; demand for reskilling high', 'Corporate training B2B channel untapped'],
                'threats': ['Free resources (YouTube, freeCodeCamp) lowering willingness to pay', 'Coding bootcamp market crowded'],
            },
        },
    ],

    # ── Finance ──────────────────────────────────────────────────────────────
    'finance': [
        {
            'name': 'Greenway Financial Planning',
            'tagline': 'Fee-only financial planning for first-gen wealth builders.',
            'description': (
                'Greenway Financial Planning provides flat-fee financial advice '
                'to first-generation wealth builders — people whose parents never '
                'had a financial advisor. We specialize in student loan strategy, '
                'first-home buying, and tax-efficient investing for clients aged 25–40.'
            ),
            'founding_date': date(2021, 6, 1),
            'legal_structure': 'sole_proprietorship',
            'status': 'launched',
            'sub_sector': 'Fee-Only Financial Planning',
            'city': 'Chicago', 'state': 'IL', 'country': 'USA',
            'geographic_scope': 'national',
            'operates_online': True, 'operates_physically': True,
            'target_demographics': 'HENRYs (High Earners Not Rich Yet), first-gen college grads, millennials with student loans',
            'target_psychographics': 'Financially anxious; wants a plan not just a product; distrustful of commission-based advisors',
            'target_age_min': 25, 'target_age_max': 42,
            'target_income_min': 60000, 'target_income_max': 200000,
            'target_gender': 'All',
            'target_location_description': 'Chicago metro + national virtual',
            'products_services_summary': 'Flat-fee financial plans ($1,500 one-time), ongoing advisory retainer ($250/mo), student loan consulting ($500 one-time).',
            'primary_product_type': 'service',
            'startup_costs': 18000.0,
            'monthly_operating_expenses': 6500.0,
            'monthly_revenue_projection': 15000.0,
            'annual_revenue_projection': 180000.0,
            'revenue_projection_year1': 180000.0,
            'revenue_projection_year3': 420000.0,
            'revenue_projection_year5': 800000.0,
            'break_even_point_months': 6,
            'break_even_revenue': 7000.0,
            'funding_received': 0.0,
            'funding_needed': 50000.0,
            'funding_sources': 'Bootstrapped',
            'pricing_strategy': 'Transparent flat-fee; no AUM, no commissions',
            'budget_range': '10k_50k',
            'main_competitors': 'Facet Wealth, XY Planning Network advisors, Ellevest',
            'competitive_advantage': 'Genuine niche (first-gen wealth builders); founder story resonates deeply with target',
            'unique_value_proposition': "Financial planning designed for people whose parents couldn't teach them this stuff.",
            'marketing_channels': 'Podcast sponsorships, Instagram financial education, CFP referral network, LinkedIn',
            'marketing_budget_monthly': 1200.0,
            'brand_keywords': 'transparent, empowering, accessible, first-gen, jargon-free',
            'brand_colors': '#065F46, #D1FAE5, #1F2937',
            'brand_tone': 'Knowledgeable but approachable, never condescending',
            'social_media_instagram': '@greenwayfinancial',
            'social_media_linkedin': '@greenwayfinancialplanning',
            'num_employees': 2, 'num_contractors': 1,
            'hours_of_operation': 'Mon–Fri 9am–5pm; virtual appointments evenings by request',
            'key_suppliers': 'eMoney (planning software), Redtail (CRM), Zoom, QuickBooks',
            'production_process': 'Discovery call → data gathering → plan draft → delivery meeting → annual review',
            'technology_used': 'eMoney Advisor, Redtail CRM, Zoom, Calendly, DocuSign',
            'mission_statement': 'Close the financial planning gap for first-generation wealth builders.',
            'vision_statement': 'Every first-gen American has access to an honest, affordable financial plan.',
            'goal_year1': 'Reach 50 ongoing retainer clients; $180k revenue',
            'goal_year3': 'Hire 2 additional planners; launch online course; $420k revenue',
            'goal_year5': 'Multi-advisor RIA firm; $800k+ revenue',
            'exit_strategy': 'Join an ensemble RIA or sell book of business to successor advisor',
            'is_public': True,
            'products': [
                {'name': 'Comprehensive Financial Plan', 'type': 'service', 'category': 'Financial Planning',
                 'description': 'One-time deep-dive financial plan covering goals, debt, investments, insurance.',
                 'cost_to_produce': 300.0, 'price_to_charge': 1500.0, 'estimated_monthly_sales': 6},
                {'name': 'Ongoing Advisory Retainer', 'type': 'service', 'category': 'Retainer',
                 'description': 'Monthly retainer: plan updates, tax strategy, unlimited email Q&A.',
                 'cost_to_produce': 60.0, 'price_to_charge': 250.0, 'estimated_monthly_sales': 45},
            ],
            'swot': {
                'strengths': ['Strong founder personal brand', 'Zero conflict of interest (fee-only)', 'Defensible niche'],
                'weaknesses': ['Solo advisor capacity limit', 'Not securities licensed (no portfolio management)'],
                'opportunities': ['$53T generational wealth transfer underway', 'First-gen population underserved and growing'],
                'threats': ['Robo-advisors offering free basic planning', 'CFP exam rigor limits associate hiring pool'],
            },
        },
    ],

    # ── Real Estate ──────────────────────────────────────────────────────────
    'real_estate': [
        {
            'name': 'Lumen Properties',
            'tagline': 'Short-term rental management, built for owners.',
            'description': (
                'Lumen Properties manages short-term rental properties (Airbnb/VRBO) '
                'on behalf of homeowners in coastal and mountain markets. We handle '
                'pricing, guest communication, cleaning coordination, and maintenance '
                'for a 15% management fee — half the industry standard.'
            ),
            'founding_date': date(2022, 4, 1),
            'legal_structure': 'llc',
            'status': 'growing',
            'sub_sector': 'Short-Term Rental Management',
            'city': 'Asheville', 'state': 'NC', 'country': 'USA',
            'geographic_scope': 'regional',
            'operates_online': True, 'operates_physically': True,
            'target_demographics': 'Second-home owners who want passive income without the headache',
            'target_psychographics': 'Time-poor professionals; own a vacation property; frustrated with self-managing or existing managers who charge 25-30%',
            'target_age_min': 35, 'target_age_max': 60,
            'target_income_min': 120000, 'target_income_max': 500000,
            'target_gender': 'All',
            'target_location_description': 'Western NC, SC coast, Smoky Mountains',
            'products_services_summary': '15% management fee on gross rental revenue. Setup fee $499. Revenue optimization, guest management, 24/7 support.',
            'primary_product_type': 'service',
            'startup_costs': 42000.0,
            'monthly_operating_expenses': 21000.0,
            'monthly_revenue_projection': 38000.0,
            'annual_revenue_projection': 456000.0,
            'revenue_projection_year1': 456000.0,
            'revenue_projection_year3': 1200000.0,
            'revenue_projection_year5': 3000000.0,
            'break_even_point_months': 8,
            'break_even_revenue': 23000.0,
            'funding_received': 20000.0,
            'funding_needed': 100000.0,
            'funding_sources': 'Self-funded + business line of credit',
            'pricing_strategy': '15% revenue-share (no monthly minimums); transparent, no hidden fees',
            'budget_range': '10k_50k',
            'main_competitors': 'Vacasa, Evolve, local boutique managers',
            'competitive_advantage': '15% fee vs 25-30% industry average; human-first guest experience',
            'unique_value_proposition': 'Professional STR management at half the price — and actually responsive.',
            'marketing_channels': 'Referrals, real estate agent partnerships, Facebook groups, Google Local',
            'marketing_budget_monthly': 2000.0,
            'brand_keywords': 'transparent, responsive, profitable, local, trusted',
            'brand_colors': '#78350F, #FEF3C7, #1C1917',
            'brand_tone': 'Professional yet personal, reassuring',
            'social_media_instagram': '@lumenproperties',
            'social_media_facebook': '/lumenproperties',
            'num_employees': 6, 'num_contractors': 15,
            'hours_of_operation': 'Mon–Sun 8am–9pm; emergency line 24/7',
            'key_suppliers': 'PriceLabs (dynamic pricing), Guesty (PMS), Properly (cleaning coordination)',
            'production_process': 'Onboard property → optimize listing → dynamic pricing → guest comms → cleaning coordination → monthly owner report',
            'technology_used': 'Guesty, PriceLabs, Properly, Stripe, Google Workspace',
            'mission_statement': 'Make vacation rental ownership truly passive for every homeowner we serve.',
            'vision_statement': 'The go-to STR manager in every mountain and coastal market in the Southeast.',
            'goal_year1': 'Manage 80 properties; $450k in managed revenue',
            'goal_year3': '250 properties; expand to 3 new markets; $1.2M revenue',
            'goal_year5': 'Regional STR management group; $3M+ revenue; franchising',
            'exit_strategy': 'Acquisition by Vacasa, Evolve, or regional property management roll-up',
            'is_public': True,
            'products': [
                {'name': 'STR Management Service', 'type': 'service', 'category': 'Property Management',
                 'description': 'Full-service STR management: listing, pricing, guest comms, cleaning, maintenance.',
                 'cost_to_produce': 180.0, 'price_to_charge': 420.0, 'estimated_monthly_sales': 90},
            ],
            'swot': {
                'strengths': ['Price disruptor in a high-margin category', 'Strong local knowledge and cleaner network'],
                'weaknesses': ['Labor-intensive; quality depends on contractor reliability'],
                'opportunities': ['STR market expanding in secondary mountain/coastal markets', 'AI pricing tools widening our edge'],
                'threats': ['Airbnb entering management services directly', 'Local STR regulation tightening'],
            },
        },
    ],

    # ── Fitness ──────────────────────────────────────────────────────────────
    'fitness': [
        {
            'name': 'Form Athletics',
            'tagline': 'Strength coaching for people who hate the gym.',
            'description': (
                'Form Athletics delivers online strength and conditioning coaching '
                'to busy professionals who want results without stepping inside a '
                'commercial gym. 3 sessions per week, custom programming, and '
                'weekly video check-ins with a certified coach.'
            ),
            'founding_date': date(2022, 7, 1),
            'legal_structure': 'sole_proprietorship',
            'status': 'launched',
            'sub_sector': 'Online Personal Training',
            'city': 'Remote', 'state': 'TX', 'country': 'USA',
            'geographic_scope': 'national',
            'operates_online': True, 'operates_physically': False,
            'target_demographics': 'Professionals 30–50, desk jobs, limited time, frustrated with plateaus',
            'target_psychographics': 'Goal-oriented; have tried and quit gym memberships; willing to invest in accountability',
            'target_age_min': 28, 'target_age_max': 52,
            'target_income_min': 75000, 'target_income_max': 250000,
            'target_gender': 'All',
            'target_location_description': 'United States (national online)',
            'products_services_summary': '1-on-1 coaching ($299/mo), group coaching program ($89/mo), 12-week transformation ($999 one-time).',
            'primary_product_type': 'service',
            'startup_costs': 8000.0,
            'monthly_operating_expenses': 3200.0,
            'monthly_revenue_projection': 14000.0,
            'annual_revenue_projection': 168000.0,
            'revenue_projection_year1': 168000.0,
            'revenue_projection_year3': 480000.0,
            'revenue_projection_year5': 1200000.0,
            'break_even_point_months': 4,
            'break_even_revenue': 3500.0,
            'funding_received': 0.0,
            'funding_needed': 30000.0,
            'funding_sources': 'Bootstrapped',
            'pricing_strategy': 'High-touch premium for 1:1; scalable group tier for volume',
            'budget_range': '1k_10k',
            'main_competitors': 'Future, Caliber, local personal trainers, fitness apps',
            'competitive_advantage': 'Real coach, real check-ins; not an app with a generic algorithm',
            'unique_value_proposition': 'A real coach who actually knows your name, your schedule, and your goals.',
            'marketing_channels': 'Instagram transformation posts, referral rewards, LinkedIn',
            'marketing_budget_monthly': 800.0,
            'brand_keywords': 'strong, consistent, real, no-BS, results',
            'brand_colors': '#1E1E1E, #F97316, #FFFFFF',
            'brand_tone': 'Direct, motivating, human',
            'social_media_instagram': '@formathletics',
            'social_media_tiktok': '@formathletics',
            'num_employees': 1, 'num_contractors': 2,
            'hours_of_operation': 'Flexible; client check-ins Mon/Wed/Fri',
            'key_suppliers': 'TrueCoach (platform), Calendly, Stripe, Loom',
            'production_process': 'Intake call → custom programming → weekly video check-in → monthly adjustment',
            'technology_used': 'TrueCoach, Stripe, Zoom, Notion, Loom',
            'mission_statement': 'Help busy people build strength that lasts a lifetime.',
            'vision_statement': 'The go-to remote coaching brand for career-driven adults.',
            'goal_year1': 'Scale to 60 active 1:1 clients; $168k revenue',
            'goal_year3': 'Hire 3 associate coaches; launch group product; $480k revenue',
            'goal_year5': 'Coaching franchise model; $1M+ revenue',
            'exit_strategy': 'Merge with larger fitness platform or sell coaching business',
            'is_public': True,
            'products': [
                {'name': '1-on-1 Monthly Coaching', 'type': 'service', 'category': 'Coaching',
                 'description': 'Custom programming + weekly video check-ins + unlimited messaging.',
                 'cost_to_produce': 60.0, 'price_to_charge': 299.0, 'estimated_monthly_sales': 38},
                {'name': '12-Week Transformation Program', 'type': 'service', 'category': 'Program',
                 'description': 'Structured 12-week strength plan with biweekly check-ins.',
                 'cost_to_produce': 150.0, 'price_to_charge': 999.0, 'estimated_monthly_sales': 6},
            ],
            'swot': {
                'strengths': ['Very low overhead; near 80% margin on 1:1 coaching', 'Strong client retention (avg 9 months)'],
                'weaknesses': ['Owner-operator bottleneck limits growth', 'No passive revenue stream yet'],
                'opportunities': ['Corporate wellness trend driving B2B demand', 'Group program could scale to 200+ members'],
                'threats': ['AI fitness apps becoming more sophisticated', 'Market commoditizing around $150/mo price point'],
            },
        },
    ],

    # ── Consulting ───────────────────────────────────────────────────────────
    'consulting': [
        {
            'name': 'Meridian Operations Group',
            'tagline': 'Operational excellence for growing manufacturing firms.',
            'description': (
                'Meridian Operations Group helps small and mid-size manufacturers '
                '(10–200 employees) reduce waste, shorten lead times, and '
                'implement lean operations. We deliver results through on-site '
                'assessments, process redesign, and embedded team coaching.'
            ),
            'founding_date': date(2020, 3, 1),
            'legal_structure': 'llc',
            'status': 'growing',
            'sub_sector': 'Operations / Lean Manufacturing Consulting',
            'city': 'Cleveland', 'state': 'OH', 'country': 'USA',
            'geographic_scope': 'regional',
            'operates_online': True, 'operates_physically': True,
            'target_demographics': 'CEOs and COOs of 10–200 person manufacturers in the Midwest',
            'target_psychographics': 'Struggling with inconsistent quality and rising labor costs; wants systematic solutions not generic advice',
            'target_age_min': 38, 'target_age_max': 62,
            'target_income_min': 150000, 'target_income_max': 1000000,
            'target_gender': 'All',
            'target_location_description': 'Ohio, Michigan, Indiana, Pennsylvania',
            'products_services_summary': 'Operational assessment ($8,500), 90-day lean transformation ($45,000), monthly retainer coaching ($4,500/mo).',
            'primary_product_type': 'service',
            'startup_costs': 35000.0,
            'monthly_operating_expenses': 22000.0,
            'monthly_revenue_projection': 62000.0,
            'annual_revenue_projection': 744000.0,
            'revenue_projection_year1': 744000.0,
            'revenue_projection_year3': 1800000.0,
            'revenue_projection_year5': 4000000.0,
            'break_even_point_months': 5,
            'break_even_revenue': 25000.0,
            'funding_received': 0.0,
            'funding_needed': 75000.0,
            'funding_sources': 'Bootstrapped from first client',
            'pricing_strategy': 'Project-based for transformations; retainer for ongoing coaching',
            'budget_range': '10k_50k',
            'main_competitors': 'Big 4 consulting arms, regional operations consultants, McKinsey (enterprise tier)',
            'competitive_advantage': 'Deep manufacturing floor experience; not MBAs selling slide decks',
            'unique_value_proposition': 'We fix your ops from the floor up — no jargon, no theory, just results.',
            'marketing_channels': 'Manufacturing trade associations, LinkedIn, referral network, speaking at regional expos',
            'marketing_budget_monthly': 2500.0,
            'brand_keywords': 'results, practical, systematic, respected, experienced',
            'brand_tone': 'Direct, credible, no fluff',
            'social_media_linkedin': '@meridianopsgroup',
            'num_employees': 5, 'num_contractors': 4,
            'hours_of_operation': 'Mon–Fri 7am–6pm; on-site as needed',
            'key_suppliers': 'None (service business); tools: Notion, MS Office, Minitab',
            'production_process': 'Discovery → assessment → proposal → transformation project → post-project retainer',
            'technology_used': 'Notion, Minitab (statistical), MS Teams, Calendly',
            'mission_statement': 'Help American manufacturers compete with operational excellence.',
            'vision_statement': 'Revitalize Midwest manufacturing one plant at a time.',
            'goal_year1': 'Close 8 transformation projects; $740k revenue',
            'goal_year3': 'Team of 10; enter food manufacturing vertical; $1.8M revenue',
            'goal_year5': 'National reach; $4M revenue; methodology licensing',
            'exit_strategy': 'Merge with larger management consulting firm or sell to private equity',
            'is_public': True,
            'products': [
                {'name': 'Operational Assessment', 'type': 'service', 'category': 'Consulting',
                 'description': '3-day on-site assessment + detailed improvement roadmap.',
                 'cost_to_produce': 2500.0, 'price_to_charge': 8500.0, 'estimated_monthly_sales': 3},
                {'name': '90-Day Lean Transformation', 'type': 'service', 'category': 'Consulting',
                 'description': 'Embedded lean transformation: VSM, kaizen events, KPI systems.',
                 'cost_to_produce': 15000.0, 'price_to_charge': 45000.0, 'estimated_monthly_sales': 1},
                {'name': 'Monthly Operations Retainer', 'type': 'service', 'category': 'Retainer',
                 'description': 'Monthly coaching, KPI reviews, continuous improvement support.',
                 'cost_to_produce': 1200.0, 'price_to_charge': 4500.0, 'estimated_monthly_sales': 8},
            ],
            'swot': {
                'strengths': ['Deep credibility on the manufacturing floor', 'High project revenue per engagement'],
                'weaknesses': ['Highly people-dependent; hard to scale quickly'],
                'opportunities': ['Reshoring trend driving domestic manufacturing investment', 'Government grants for SMB manufacturing improvement'],
                'threats': ['Economic slowdown freezes capex and consulting budgets', 'Software tools enabling DIY lean implementation'],
            },
        },
    ],

    # ── Fashion ──────────────────────────────────────────────────────────────
    'fashion': [
        {
            'name': 'Seams Collective',
            'tagline': 'Sustainable workwear designed for women on the move.',
            'description': (
                'Seams Collective makes elevated workwear from deadstock fabrics '
                'and GOTS-certified organic cotton. Each piece is designed to '
                'transition from board room to dinner without a wardrobe change. '
                'Sold DTC online; made in limited runs to minimize waste.'
            ),
            'founding_date': date(2023, 1, 20),
            'legal_structure': 'llc',
            'status': 'launched',
            'sub_sector': 'Sustainable Apparel / DTC',
            'city': 'Los Angeles', 'state': 'CA', 'country': 'USA',
            'geographic_scope': 'national',
            'operates_online': True, 'operates_physically': False,
            'target_demographics': 'Professional women 28–45 in corporate or creative industries',
            'target_psychographics': 'Environmentally conscious; willing to pay more for quality; values versatility and ethics',
            'target_age_min': 26, 'target_age_max': 48,
            'target_income_min': 70000, 'target_income_max': 250000,
            'target_gender': 'Female',
            'target_location_description': 'National US with focus on major metro areas',
            'products_services_summary': 'Blazers ($185–220), trousers ($145–175), versatile dresses ($165–195). Limited seasonal drops.',
            'primary_product_type': 'product',
            'startup_costs': 68000.0,
            'monthly_operating_expenses': 19000.0,
            'monthly_revenue_projection': 35000.0,
            'annual_revenue_projection': 420000.0,
            'revenue_projection_year1': 420000.0,
            'revenue_projection_year3': 1100000.0,
            'revenue_projection_year5': 2600000.0,
            'break_even_point_months': 9,
            'break_even_revenue': 21000.0,
            'funding_received': 35000.0,
            'funding_needed': 180000.0,
            'funding_sources': 'Angel investor + founder investment',
            'pricing_strategy': 'Mid-premium pricing; limited drops create scarcity without luxury price',
            'budget_range': '50k_100k',
            'main_competitors': 'Everlane, Banana Republic, M.M. LaFleur, Reformation',
            'competitive_advantage': 'Deadstock sourcing = unique fabrics per run; zero-waste ethos resonates with target',
            'unique_value_proposition': "The last blazer you'll need to buy — and the last one landfilled.",
            'marketing_channels': 'Instagram, Pinterest, sustainability-focused influencers, email drops',
            'marketing_budget_monthly': 3500.0,
            'brand_keywords': 'sustainable, polished, intentional, versatile, limited',
            'brand_colors': '#4B5563, #F3F4F6, #D97706',
            'brand_tone': 'Smart, aspirational, values-driven',
            'social_media_instagram': '@seamscollective',
            'social_media_pinterest': '@seamscollective',
            'num_employees': 4, 'num_contractors': 3,
            'hours_of_operation': 'Mon–Fri 9am–5pm PT',
            'key_suppliers': 'Fabric sourcer (deadstock LA warehouse), GOTS-certified cotton mill, LA Cut & Sew manufacturer',
            'production_process': 'Design → deadstock fabric sourcing → sample → limited production run → drop launch',
            'technology_used': 'Shopify, Klaviyo, Gorgias, ShipBob',
            'mission_statement': 'Prove that professional style and environmental responsibility are the same thing.',
            'vision_statement': 'Become the defining sustainable workwear brand for professional women.',
            'goal_year1': 'Launch 3 seasonal drops; $420k revenue; 4,000 email subscribers',
            'goal_year3': 'Wholesale in 20 boutiques; $1.1M revenue',
            'goal_year5': 'International expansion; $2.5M+ revenue; B-Corp certification',
            'exit_strategy': 'Brand acquisition by sustainable fashion conglomerate (e.g. PVH, Eileen Fisher)',
            'is_public': True,
            'products': [
                {'name': 'Structured Blazer', 'type': 'product', 'category': 'Outerwear',
                 'description': 'Deadstock wool-blend blazer. Limited run per colorway.',
                 'cost_to_produce': 62.0, 'price_to_charge': 195.0, 'estimated_monthly_sales': 85},
                {'name': 'Tailored Trouser', 'type': 'product', 'category': 'Bottoms',
                 'description': 'GOTS organic cotton trouser with straight leg.',
                 'cost_to_produce': 48.0, 'price_to_charge': 155.0, 'estimated_monthly_sales': 110},
                {'name': 'Shift Dress', 'type': 'product', 'category': 'Dresses',
                 'description': 'Versatile deadstock silk-blend shift dress. Day to evening.',
                 'cost_to_produce': 55.0, 'price_to_charge': 175.0, 'estimated_monthly_sales': 70},
            ],
            'swot': {
                'strengths': ['Deadstock model = unique inventory + sustainability story', 'Strong Instagram engagement with target demo'],
                'weaknesses': ['Deadstock availability unpredictable', 'Small team limits production scale'],
                'opportunities': ['Sustainable fashion market growing 15% YoY', 'Corporate gifting and bulk orders untapped'],
                'threats': ['Fast fashion brands launching "sustainability" lines', 'Supply chain delays for domestic manufacturing'],
            },
        },
    ],

    # ── Nonprofit ────────────────────────────────────────────────────────────
    'nonprofit': [
        {
            'name': 'RootWork Community Garden',
            'tagline': 'Growing food security and community, one plot at a time.',
            'description': (
                'RootWork is a 501(c)(3) nonprofit operating urban community gardens '
                'in food-insecure neighborhoods in Baltimore. We provide free raised '
                'garden plots, seeds, and training to 200+ families annually, '
                'while running youth agricultural education programs in local schools.'
            ),
            'founding_date': date(2019, 4, 1),
            'legal_structure': 'nonprofit',
            'status': 'growing',
            'sub_sector': 'Urban Agriculture / Food Security',
            'city': 'Baltimore', 'state': 'MD', 'country': 'USA',
            'geographic_scope': 'local',
            'operates_online': False, 'operates_physically': True,
            'target_demographics': 'Families in food-insecure Baltimore neighborhoods; youth 8–18 in partner schools',
            'target_psychographics': 'Community-oriented; values self-sufficiency; limited access to fresh produce',
            'target_age_min': 8, 'target_age_max': 70,
            'target_gender': 'All',
            'target_location_description': 'Baltimore City, MD',
            'products_services_summary': 'Free community garden plots, seed/tool library, youth programs, volunteer events, annual harvest festival.',
            'primary_product_type': 'service',
            'startup_costs': 28000.0,
            'monthly_operating_expenses': 14000.0,
            'monthly_revenue_projection': 18000.0,
            'annual_revenue_projection': 216000.0,
            'revenue_projection_year1': 216000.0,
            'revenue_projection_year3': 380000.0,
            'revenue_projection_year5': 650000.0,
            'break_even_point_months': 3,
            'break_even_revenue': 14000.0,
            'funding_received': 120000.0,
            'funding_needed': 150000.0,
            'funding_sources': 'USDA BFRDP grant, Baltimore Community Foundation, individual donors',
            'pricing_strategy': 'Grant-funded service delivery; corporate sponsor tiers $5k–$50k',
            'budget_range': '100k_500k',
            'main_competitors': 'N/A (mission-aligned orgs are partners not competitors)',
            'competitive_advantage': 'Deep community trust built over 5 years; bilingual staff; proven model',
            'unique_value_proposition': 'More than a garden — a neighborhood anchor for food access and youth development.',
            'marketing_channels': 'Community events, city government partnerships, social media, local press',
            'marketing_budget_monthly': 500.0,
            'brand_keywords': 'community, nourishment, resilience, youth, growth',
            'brand_colors': '#15803D, #FEF9C3, #78350F',
            'brand_tone': 'Warm, community-centered, hopeful',
            'social_media_instagram': '@rootworkbaltimore',
            'social_media_facebook': '/rootworkbaltimore',
            'num_employees': 6, 'num_contractors': 4,
            'hours_of_operation': 'Mon–Sat 8am–5pm (gardens open sunrise–sunset)',
            'key_suppliers': 'Baker Creek seeds, Baltimore City Parks (land lease), Home Depot Foundation (tools)',
            'production_process': 'Garden plot assignment → orientation → ongoing support → harvest events → year-end report for funders',
            'technology_used': 'Salesforce Nonprofit, Mailchimp, Eventbrite, Google Workspace',
            'mission_statement': 'Cultivate food security, community connection, and youth opportunity through urban agriculture.',
            'vision_statement': 'A Baltimore where every family has access to fresh food and the skills to grow their own.',
            'goal_year1': 'Expand to 250 active plots; launch 3 school programs',
            'goal_year3': 'Open 2nd garden site; grow to 500 families served annually',
            'goal_year5': 'Replicable model adopted in 5 other mid-Atlantic cities',
            'exit_strategy': 'N/A — perpetual mission; succession planning for founder transition',
            'is_public': True,
            'products': [
                {'name': 'Community Garden Plot (Annual)', 'type': 'service', 'category': 'Programs',
                 'description': 'Annual raised bed plot assignment with seeds, soil, and training. Free to qualifying families.',
                 'cost_to_produce': 280.0, 'price_to_charge': 0.0, 'estimated_monthly_sales': 200},
                {'name': 'Youth Agricultural Education Program', 'type': 'service', 'category': 'Education',
                 'description': '10-week in-school curriculum on growing food, nutrition, and ecology.',
                 'cost_to_produce': 4500.0, 'price_to_charge': 0.0, 'estimated_monthly_sales': 3},
            ],
            'swot': {
                'strengths': ['Deep community trust', 'Proven model with measurable outcomes', 'Strong grant track record'],
                'weaknesses': ['Grant-dependent revenue is volatile', 'Single city limits scale'],
                'opportunities': ['USDA urban agriculture funding increasing', 'Corporate ESG budgets seeking community partners'],
                'threats': ['City land lease renewal risk', 'Staff turnover at nonprofit wages'],
            },
        },
    ],

    # ── Beauty ───────────────────────────────────────────────────────────────
    'beauty': [
        {
            'name': 'Luxe Ritual',
            'tagline': 'Luxury skincare rituals, minus the luxury price.',
            'description': (
                'Luxe Ritual creates science-backed, fragrance-free skincare '
                'formulated for sensitive and melanin-rich skin. Sold DTC with '
                'a 60-day guarantee. Our dermatologist-reviewed formulas use '
                'pharmaceutical-grade actives at clinically effective concentrations.'
            ),
            'founding_date': date(2023, 2, 1),
            'legal_structure': 'llc',
            'status': 'pre_launch',
            'sub_sector': 'Skincare / DTC Beauty',
            'city': 'Houston', 'state': 'TX', 'country': 'USA',
            'geographic_scope': 'national',
            'operates_online': True, 'operates_physically': False,
            'target_demographics': 'Women of color 25–45 frustrated with skincare not formulated for their skin',
            'target_psychographics': 'Ingredient-conscious; influenced by dermatologists not celebrities; willing to invest in effective products',
            'target_age_min': 22, 'target_age_max': 50,
            'target_income_min': 50000, 'target_income_max': 200000,
            'target_gender': 'Female',
            'target_location_description': 'National US',
            'products_services_summary': 'Barrier Repair Serum ($58), Brightening Moisturizer ($54), SPF 50 Face Lotion ($48). Subscription option saves 20%.',
            'primary_product_type': 'product',
            'startup_costs': 72000.0,
            'monthly_operating_expenses': 15000.0,
            'monthly_revenue_projection': 22000.0,
            'annual_revenue_projection': 264000.0,
            'revenue_projection_year1': 264000.0,
            'revenue_projection_year3': 950000.0,
            'revenue_projection_year5': 2800000.0,
            'break_even_point_months': 10,
            'break_even_revenue': 17000.0,
            'funding_received': 50000.0,
            'funding_needed': 200000.0,
            'funding_sources': 'Pre-seed from female-focused angel network',
            'pricing_strategy': 'Mid-premium DTC; subscription discount drives LTV',
            'budget_range': '50k_100k',
            'main_competitors': 'CeraVe, Fenty Skin, The Ordinary, Black Girl Sunscreen',
            'competitive_advantage': 'Dermatologist-reviewed formulas + targeted melanin-rich skin focus + zero fragrance',
            'unique_value_proposition': 'The first skincare line built specifically for sensitive skin that is also melanin-rich.',
            'marketing_channels': 'Black beauty influencers, TikTok skincare community, paid Meta, dermatologist partnerships',
            'marketing_budget_monthly': 4000.0,
            'brand_keywords': 'science-backed, inclusive, effective, fragrance-free, dermatologist-reviewed',
            'brand_colors': '#1C1917, #F5F0EB, #B45309',
            'brand_tone': 'Confident, knowledgeable, inclusive',
            'social_media_instagram': '@luxeritual',
            'social_media_tiktok': '@luxeritual',
            'num_employees': 2, 'num_contractors': 5,
            'hours_of_operation': 'Mon–Fri 9am–5pm CT',
            'key_suppliers': 'Maesa (contract manufacturer), OFC (packaging), Logiwa (3PL)',
            'production_process': 'Formulation with dermatologist → stability testing → FDA OTC compliance → contract manufacturing → 3PL fulfillment',
            'technology_used': 'Shopify, Klaviyo, Recharge (subscriptions), Gorgias',
            'mission_statement': "Formulate skincare that actually works for the skin that was left out of beauty's equation.",
            'vision_statement': 'The most trusted skincare brand for women of color globally.',
            'goal_year1': 'Launch 3 SKUs; reach 2,000 subscribers; $264k revenue',
            'goal_year3': 'Enter Sephora; 8 SKUs; $950k revenue',
            'goal_year5': 'International expansion; $3M+ revenue; full body care line',
            'exit_strategy': 'Strategic acquisition by L\'Oréal, Unilever, or Procter & Gamble',
            'is_public': True,
            'products': [
                {'name': 'Barrier Repair Serum', 'type': 'product', 'category': 'Skincare',
                 'description': '2% niacinamide + ceramide barrier repair serum. Fragrance-free.',
                 'cost_to_produce': 11.0, 'price_to_charge': 58.0, 'estimated_monthly_sales': 180},
                {'name': 'Brightening Moisturizer', 'type': 'product', 'category': 'Skincare',
                 'description': 'Tranexamic acid + vitamin C moisturizer for hyperpigmentation.',
                 'cost_to_produce': 10.0, 'price_to_charge': 54.0, 'estimated_monthly_sales': 150},
                {'name': 'SPF 50 Daily Face Lotion', 'type': 'product', 'category': 'Sunscreen',
                 'description': 'No white cast SPF 50 mineral/chemical hybrid. Dermatologist-tested.',
                 'cost_to_charge': 9.0, 'price_to_charge': 48.0, 'estimated_monthly_sales': 140},
            ],
            'swot': {
                'strengths': ['Underserved niche with rapidly growing purchasing power', 'Dermatologist validation = trust signal'],
                'weaknesses': ['Pre-launch; no track record yet', 'Small team, limited bandwidth for growth'],
                'opportunities': ['Inclusive beauty market growing to $70B+', 'TikTok skincare community massive discovery channel'],
                'threats': ['Large brands pivoting to "inclusive" formulas', 'Regulatory changes for OTC SPF claims'],
            },
        },
    ],

    # ── Entertainment ────────────────────────────────────────────────────────
    'entertainment': [
        {
            'name': 'Arcade Wave',
            'tagline': 'The mobile gaming studio for the indie generation.',
            'description': (
                'Arcade Wave is an indie mobile game studio focused on '
                'premium casual games with no ads and no pay-to-win mechanics. '
                'We build games for players who grew up on classic arcade titles '
                'and want that pure experience on their phone.'
            ),
            'founding_date': date(2022, 10, 1),
            'legal_structure': 'llc',
            'status': 'launched',
            'sub_sector': 'Mobile Game Development',
            'city': 'Seattle', 'state': 'WA', 'country': 'USA',
            'geographic_scope': 'international',
            'operates_online': True, 'operates_physically': False,
            'target_demographics': 'Nostalgic gamers 22–40 who value clean gameplay over monetization schemes',
            'target_psychographics': 'Willing to pay once for quality; hates ads; grew up on SNES/Game Boy; plays during commute',
            'target_age_min': 20, 'target_age_max': 42,
            'target_income_min': 40000, 'target_income_max': 150000,
            'target_gender': 'Male-skewing (65/35)',
            'target_location_description': 'US, UK, Canada, Australia',
            'products_services_summary': 'Premium mobile games ($2.99–$4.99 one-time purchase on iOS/Android). 3 titles published; 2 in development.',
            'primary_product_type': 'product',
            'startup_costs': 55000.0,
            'monthly_operating_expenses': 18000.0,
            'monthly_revenue_projection': 28000.0,
            'annual_revenue_projection': 336000.0,
            'revenue_projection_year1': 336000.0,
            'revenue_projection_year3': 900000.0,
            'revenue_projection_year5': 2200000.0,
            'break_even_point_months': 10,
            'break_even_revenue': 20000.0,
            'funding_received': 30000.0,
            'funding_needed': 150000.0,
            'funding_sources': 'Epic Games MegaGrant + founder investment',
            'pricing_strategy': 'One-time premium purchase; no ads, no IAP; occasional bundle sales',
            'budget_range': '10k_50k',
            'main_competitors': 'Devolver Digital, Noodlecake, Capy Games',
            'competitive_advantage': 'No-ads, no-IAP brand promise building cult following; App Store editorial favorite',
            'unique_value_proposition': 'Real games. One price. No catch.',
            'marketing_channels': 'App Store optimization, YouTube indie game channels, Twitter/X gaming community, TouchArcade',
            'marketing_budget_monthly': 2200.0,
            'brand_keywords': 'pure, arcade, honest, premium, nostalgia',
            'brand_colors': '#6D28D9, #1E1B4B, #FDE68A',
            'brand_tone': 'Playful, confident, community-first',
            'social_media_twitter': '@arcadewavegames',
            'social_media_instagram': '@arcadewavegames',
            'num_employees': 4, 'num_contractors': 3,
            'hours_of_operation': 'Async team across US timezones',
            'key_suppliers': 'Unity, Apple App Store, Google Play, Xsolla (payments)',
            'production_process': 'Prototype → internal playtest → soft launch → feature based on reviews → global launch',
            'technology_used': 'Unity, C#, Xcode, Android Studio, GitHub, Discord',
            'mission_statement': 'Prove that honesty is a viable business model in mobile games.',
            'vision_statement': 'The most trusted mobile game studio for players who hate paywalls.',
            'goal_year1': 'Launch 2 new titles; reach $300k cumulative revenue',
            'goal_year3': 'Portfolio of 10 titles; Steam expansion; $900k revenue',
            'goal_year5': 'Console port of flagship title; $2M+ revenue',
            'exit_strategy': 'Acquisition by AA or indie-publishing label (Annapurna, Devolver, Humble)',
            'is_public': True,
            'products': [
                {'name': 'Gridlock (iOS/Android)', 'type': 'product', 'category': 'Mobile Game',
                 'description': 'Arcade puzzle game. One-time purchase $2.99. 4.8 stars.',
                 'cost_to_produce': 0.30, 'price_to_charge': 2.99, 'estimated_monthly_sales': 3200},
                {'name': 'Neon Drift (iOS/Android)', 'type': 'product', 'category': 'Mobile Game',
                 'description': 'Retro racing game. One-time purchase $3.99. 4.7 stars.',
                 'cost_to_produce': 0.40, 'price_to_charge': 3.99, 'estimated_monthly_sales': 2400},
            ],
            'swot': {
                'strengths': ['Brand promise resonates with fed-up premium players', 'App Store editorial coverage reduces paid CAC'],
                'weaknesses': ['Low per-unit revenue requires high volume', 'Long dev cycles vs. hypercasual studios'],
                'opportunities': ['Steam mobile port channel largely untapped', 'Subscription bundles (Apple Arcade) interested in premium titles'],
                'threats': ['Discovery on App Store dominated by big ad spenders', 'Piracy in international markets'],
            },
        },
    ],

}

# Fallback for sectors without a specific template
_FALLBACK_SECTOR = 'technology'


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def list_seedable_sectors() -> list[str]:
    """Return all sector slugs that have at least one demo template."""
    return sorted(DEMO_TEMPLATES.keys())


def seed_demo_business(
    owner,
    sector_slug: Optional[str] = None,
    set_as_active: bool = True,
) -> Business:
    """
    Create and save a fully-populated demo Business for *owner*.

    Args:
        owner:        A User MongoEngine document (the profile owner).
        sector_slug:  Slug of the sector to use (e.g. 'technology', 'fitness').
                      Pass None to pick a random sector.
        set_as_active: If True, set this business as the user's active_business.

    Returns:
        The saved Business document.
    """
    from datetime import datetime, timezone

    # ---- Pick template ----
    if sector_slug and sector_slug in DEMO_TEMPLATES:
        templates = DEMO_TEMPLATES[sector_slug]
    elif sector_slug:
        # Unknown slug — try to fall back gracefully
        templates = DEMO_TEMPLATES.get(_FALLBACK_SECTOR, [])
    else:
        # Random sector
        sector_slug = random.choice(list(DEMO_TEMPLATES.keys()))
        templates = DEMO_TEMPLATES[sector_slug]

    tpl = random.choice(templates).copy()

    # ---- Pop non-Business keys ----
    products_data: list[dict] = tpl.pop('products', [])
    swot_data: dict = tpl.pop('swot', {})

    # ---- Resolve sector reference ----
    sector_obj = (
        BusinessSector.objects(slug=sector_slug).first()
        or BusinessSector.objects(name__icontains=sector_slug.replace('_', ' ')).first()
    )

    # ---- Build Business ----
    biz = Business(owner=owner, **tpl)
    if sector_obj:
        biz.sector = sector_obj

    biz.calculate_completeness()
    biz.updated_at = datetime.now(timezone.utc)
    biz.save()

    # ---- Products ----
    for pd in products_data:
        prod = Product(business=biz, **pd)
        prod.save()

    # ---- SWOT ----
    if swot_data:
        swot = SwotAnalysis(
            business=biz,
            strengths=swot_data.get('strengths', []),
            weaknesses=swot_data.get('weaknesses', []),
            opportunities=swot_data.get('opportunities', []),
            threats=swot_data.get('threats', []),
            ai_suggestions_generated=True,
        )
        swot.save()

    # ---- Optionally set as active ----
    if set_as_active:
        from datetime import datetime, timezone as tz
        owner.active_business = biz
        owner.updated_at = datetime.now(tz.utc)
        owner.save()

    return biz

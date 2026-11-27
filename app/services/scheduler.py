"""
scheduler.py - APScheduler jobs for background refresh tasks.
"""

from __future__ import annotations

import atexit
import os
from datetime import timezone

from flask import current_app

from app.models.business import Business

_SCHEDULER = None


def _weekly_news_refresh():
    from app.services.news_service import get_business_news

    businesses = Business.objects(sector__ne=None)
    for biz in businesses:
        try:
            get_business_news(biz, force_refresh=True)
        except Exception as exc:
            current_app.logger.warning('[SCHED] weekly news refresh failed business=%s err=%s', biz.id, exc)


def _monthly_investment_refresh():
    from app.services.planning_service import is_cache_valid, generate_investment_resources

    businesses = Business.objects(sector__ne=None)
    for biz in businesses:
        try:
            if not is_cache_valid(biz):
                generate_investment_resources(biz)
        except Exception as exc:
            current_app.logger.warning('[SCHED] monthly investment refresh failed business=%s err=%s', biz.id, exc)


def init_scheduler(app):
    global _SCHEDULER

    if not app.config.get('SCHEDULER_ENABLED', True):
        app.logger.warning('[SCHED] disabled by config')
        return

    # Prevent duplicate scheduler instances under Flask debug reloader.
    if app.debug and os.environ.get('WERKZEUG_RUN_MAIN') != 'true':
        app.logger.warning('[SCHED] skipped in reloader parent process')
        return

    if _SCHEDULER is not None and _SCHEDULER.running:
        return

    try:
        from apscheduler.schedulers.background import BackgroundScheduler
        from apscheduler.triggers.cron import CronTrigger
    except Exception as exc:
        app.logger.warning('[SCHED] APScheduler not available: %s', exc)
        return

    scheduler = BackgroundScheduler(timezone=timezone.utc)

    def _weekly_job():
        with app.app_context():
            _weekly_news_refresh()

    def _monthly_job():
        with app.app_context():
            _monthly_investment_refresh()

    scheduler.add_job(
        _weekly_job,
        trigger=CronTrigger(day_of_week='mon', hour=6, minute=0),
        id='weekly_news_refresh',
        replace_existing=True,
    )
    scheduler.add_job(
        _monthly_job,
        trigger=CronTrigger(day=1, hour=7, minute=0),
        id='monthly_investment_refresh',
        replace_existing=True,
    )
    scheduler.start()
    _SCHEDULER = scheduler
    app.logger.warning('[SCHED] started with jobs: weekly_news_refresh, monthly_investment_refresh')

    atexit.register(lambda: scheduler.shutdown(wait=False) if scheduler.running else None)

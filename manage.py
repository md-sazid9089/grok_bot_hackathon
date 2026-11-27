"""
manage.py — LaunchPad CLI management commands.

Usage:
    python manage.py verify-user          --email user@example.com
    python manage.py grant-admin-investor --email user@example.com
    python manage.py revoke-admin-investor --email user@example.com
    python manage.py list-users
    python manage.py seed                 [--wipe]
    python manage.py generate-demo        --email user@example.com [--sector retail]

See cli.md for full documentation and examples.
"""
import argparse
import sys
import os

sys.path.insert(0, os.path.dirname(__file__))


# ── Helpers ────────────────────────────────────────────────────────────────────

def _get_app():
    from app import create_app
    return create_app()


def _get_user(email: str):
    from app.models.user import User
    user = User.objects(email=email.strip().lower()).first()
    if not user:
        print(f'[ERROR] No user found with email: {email}')
        sys.exit(1)
    return user


# ── Commands ───────────────────────────────────────────────────────────────────

def verify_user(email: str):
    """Mark a user as verified so their businesses appear in investor discovery."""
    app = _get_app()
    with app.app_context():
        user = _get_user(email)
        if user.is_verified:
            print(f'[INFO] {email} is already verified.')
            return
        user.is_verified = True
        user.save()
        print(f'[OK] {email} ({user.full_name}) has been verified.')


def grant_admin_investor(email: str):
    """Grant admin-investor status — allows investing without Stripe/Solana payment."""
    app = _get_app()
    with app.app_context():
        user = _get_user(email)
        if not user.is_funder:
            print(f'[WARN] {email} is not an investor account. Granting admin investor status anyway.')
        if user.is_admin_investor:
            print(f'[INFO] {email} already has admin investor status.')
            return
        user.is_admin_investor = True
        user.save()
        print(f'[OK] {email} ({user.full_name}) is now an admin investor (payment bypass enabled).')


def revoke_admin_investor(email: str):
    """Revoke admin-investor status — user must pay through Stripe/Solana again."""
    app = _get_app()
    with app.app_context():
        user = _get_user(email)
        if not user.is_admin_investor:
            print(f'[INFO] {email} does not have admin investor status.')
            return
        user.is_admin_investor = False
        user.save()
        print(f'[OK] Admin investor status revoked for {email} ({user.full_name}).')


def seed_demo(wipe=False):
    """Populate the DB with ~50 users, ~150 businesses, and ~15 investors."""
    from seed import run_seed
    run_seed(wipe=wipe)


def generate_demo(email: str, sector=None):
    """
    Generate a single fully-populated demo business for a given user.

    The business is set as the user's active business automatically.
    Use --sector to pin the business to a specific industry slug
    (e.g. retail, healthcare, technology). Omit for a random sector.
    """
    app = _get_app()
    with app.app_context():
        user = _get_user(email)
        from app.services.demo_seeder import seed_demo_business, list_seedable_sectors

        # Validate sector slug if provided
        if sector:
            valid = {s['slug'] for s in list_seedable_sectors()}
            if sector not in valid:
                print(f'[ERROR] Unknown sector slug: "{sector}"')
                print(f'[INFO]  Valid slugs: {", ".join(sorted(valid))}')
                sys.exit(1)

        try:
            biz = seed_demo_business(owner=user, sector_slug=sector or None, set_as_active=True)
            print(f'[OK] Demo business "{biz.name}" created for {email}.')
            print(f'     Business ID : {biz.id}')
            print(f'     Sector      : {biz.sector.name if biz.sector else "—"}')
            print(f'     Status      : {biz.status}')
            print(f'     Completeness: {biz.data_completeness_score:.0f}%')
        except Exception as exc:
            print(f'[ERROR] Demo generation failed: {exc}')
            sys.exit(1)


def list_users():
    """Print a table of all users with their flags."""
    app = _get_app()
    with app.app_context():
        from app.models.user import User
        users = list(User.objects().order_by('email'))
        if not users:
            print('[INFO] No users found.')
            return
        fmt = '{:<35} {:<22} {:<10} {:<10} {:<14}'
        print(fmt.format('Email', 'Name', 'Investor', 'Verified', 'AdminInvestor'))
        print('─' * 95)
        for u in users:
            print(fmt.format(
                u.email,
                u.full_name,
                'yes' if u.is_funder else 'no',
                'yes' if u.is_verified else 'no',
                'YES' if u.is_admin_investor else 'no',
            ))


# ── CLI entry ──────────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(
        description='LaunchPad management CLI',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog='See cli.md for full documentation and examples.',
    )
    sub = parser.add_subparsers(dest='command')

    p = sub.add_parser('verify-user', help='Verify a user so their businesses appear in investor discovery')
    p.add_argument('--email', required=True, help='User email address')

    p = sub.add_parser('seed', help='Populate DB with demo users, businesses, and investors')
    p.add_argument('--wipe', action='store_true', help='Delete existing seed data first')

    p = sub.add_parser('generate-demo',
                       help='Generate a single fully-populated demo business for a user')
    p.add_argument('--email',  required=True, help='User email address')
    p.add_argument('--sector', default=None,  help='Sector slug (e.g. retail, healthcare). Omit for random.')

    p = sub.add_parser('grant-admin-investor', help='Grant admin investor status (bypasses Stripe/Solana)')
    p.add_argument('--email', required=True)

    p = sub.add_parser('revoke-admin-investor', help='Revoke admin investor status')
    p.add_argument('--email', required=True)

    sub.add_parser('list-users', help='List all users with their flags')

    args = parser.parse_args()

    if args.command == 'seed':
        seed_demo(wipe=getattr(args, 'wipe', False))
    elif args.command == 'verify-user':
        verify_user(args.email)
    elif args.command == 'generate-demo':
        generate_demo(args.email, sector=getattr(args, 'sector', None))
    elif args.command == 'grant-admin-investor':
        grant_admin_investor(args.email)
    elif args.command == 'revoke-admin-investor':
        revoke_admin_investor(args.email)
    elif args.command == 'list-users':
        list_users()
    else:
        parser.print_help()
        sys.exit(1)


if __name__ == '__main__':
    main()

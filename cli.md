# LaunchPad CLI Reference

All commands are run from the project root:

```bash
python manage.py <command> [options]
```

---

## Commands

### `verify-user`
Mark a user as verified so their businesses appear in the investor discovery feed.

```bash
python manage.py verify-user --email user@example.com
```

| Option | Required | Description |
|--------|----------|-------------|
| `--email` | Yes | The user's registered email address |

**Notes:**
- Unverified users' businesses are hidden from investors.
- This does not change the user's account type (business owner vs. investor).

---

### `generate-demo`
Generate a single fully-populated demo business for a user and set it as their active business. This is the CLI replacement for the old "Generate Demo" button.

```bash
# Random sector
python manage.py generate-demo --email user@example.com

# Pin to a specific sector
python manage.py generate-demo --email user@example.com --sector retail
python manage.py generate-demo --email user@example.com --sector healthcare
python manage.py generate-demo --email user@example.com --sector technology
```

| Option | Required | Description |
|--------|----------|-------------|
| `--email` | Yes | The user's registered email address |
| `--sector` | No | Sector slug (see list below). Omit for random. |

**Available sector slugs:**

| Slug | Industry |
|------|----------|
| `retail` | Retail & E-commerce |
| `healthcare` | Healthcare & Wellness |
| `technology` | Technology & Software |
| `manufacturing` | Manufacturing |
| `construction` | Construction |
| `food_beverage` | Food & Beverage |
| `agriculture_food` | Agriculture & Food |
| `real_estate` | Real Estate |
| `banking` | Banking & Finance |
| `insurance` | Insurance |
| `automotive` | Automotive |
| `education` | Education |
| `hospitality` | Hospitality & Tourism |
| `media` | Media & Entertainment |
| `professional_scientific_technical_services` | Professional Services |

Run `python manage.py generate-demo --help` for the current list.

**Output example:**
```
[OK] Demo business "Evergreen Health Co." created for alice@example.com.
     Business ID : 6622f3b9e4b08c123abc1234
     Sector      : Healthcare
     Status      : seed
     Completeness: 87%
```

---

### `seed`
Populate the database with a full set of demo data: ~50 users, ~150 businesses, and ~15 investors. Useful for development and demo environments.

```bash
# Add seed data (won't overwrite existing)
python manage.py seed

# Wipe existing seed data first, then re-seed
python manage.py seed --wipe
```

| Option | Required | Description |
|--------|----------|-------------|
| `--wipe` | No | Delete existing seed data before inserting new data |

> **Warning:** `--wipe` deletes ALL seed-generated users, businesses, and investors. Real user accounts are not affected if they were created independently.

---

### `grant-admin-investor`
Grant admin investor status to a user. Admin investors can complete investments without going through Stripe or Solana — useful for demos, hackathon judges, or internal testing.

```bash
python manage.py grant-admin-investor --email judge@example.com
```

| Option | Required | Description |
|--------|----------|-------------|
| `--email` | Yes | The user's registered email address |

**Notes:**
- Works on both investor and business-owner accounts.
- The user will see a "Free Investment (Admin)" button on accepted offer pages.
- Revoke with `revoke-admin-investor` when no longer needed.

---

### `revoke-admin-investor`
Remove admin investor status. The user will need to pay through Stripe or Solana for future investments.

```bash
python manage.py revoke-admin-investor --email judge@example.com
```

| Option | Required | Description |
|--------|----------|-------------|
| `--email` | Yes | The user's registered email address |

---

### `list-users`
Print a table of all registered users with their key flags.

```bash
python manage.py list-users
```

**Output example:**
```
Email                               Name                   Investor   Verified   AdminInvestor
───────────────────────────────────────────────────────────────────────────────────────────────
alice@example.com                   Alice Johnson          no         yes        no
bob@ventures.io                     Bob Smith              yes        yes        YES
carol@startup.com                   Carol Williams         no         no         no
```

---

## Quick Reference

```bash
# Onboard a new business owner
python manage.py verify-user --email newuser@example.com

# Set up a hackathon judge as an admin investor
python manage.py grant-admin-investor --email judge@hackathon.org

# Create a demo business for a presentation
python manage.py generate-demo --email presenter@example.com --sector retail

# Reset and repopulate dev database
python manage.py seed --wipe

# Check user status
python manage.py list-users
```

---

## Environment

The CLI uses the same `.env` / environment config as the web application. Make sure your environment variables are set before running commands:

```bash
# Required for all commands
MONGO_URI=mongodb://localhost:27017/launchpad

# Required for generate-demo (AI autofill)
GEMINI_API_KEY=...
ANTHROPIC_API_KEY=...  # fallback
```

See `.env.example` for the full list of required variables.

# Contributing to Real Estate Management

Thank you for your interest in contributing! This document provides guidelines and information for contributors.

## Development Setup

### Prerequisites
- Python 3.10+
- Node.js 18+
- MariaDB 10.6+
- Redis

### Installation

```bash
# Set up a Frappe bench
bench init --frappe-branch version-15 frappe-bench
cd frappe-bench

# Get the app
bench get-app real_estate https://github.com/AhmedKhalid0/real_estate.git

# Create a site and install the app
bench new-site real-estate.test --db-root-password root --admin-password admin
bench --site real-estate.test install-app real_estate
bench start
```

## Development Workflow

### Branch Strategy

- `develop` — main development branch
- `main` — stable release branch
- Feature branches: `feature/your-feature-name`
- Bug fixes: `fix/bug-description`

### Making Changes

1. **Fork** the repository and create a feature branch from `develop`
2. **Write tests** for any new functionality (see Testing section)
3. **Follow code style** — run pre-commit hooks before committing
4. **Update CHANGELOG.md** with your changes under an `[Unreleased]` section
5. **Submit a Pull Request** targeting `develop`

### Code Style

- **Python**: Follow PEP 8, enforced by [Ruff](https://github.com/astral-sh/ruff)
- **JavaScript**: Enforced by ESLint and Prettier
- **SQL**: Use parameterized queries (`%(param)s`), never string interpolation
- **Translations**: All user-facing strings must use `_()` (Python) or `__()` (JS)

### Pre-commit Hooks

```bash
pip install pre-commit
pre-commit install
```

This will run Ruff (Python linting/formatting), ESLint, and Prettier on each commit.

## Testing

### Running Tests

```bash
# Run all tests
bench --site real-estate.test run-tests --app real_estate

# Run specific test
bench --site real-estate.test run-tests --module real_estate.real_estate.doctype.unit_booking.test_unit_booking
```

### Writing Tests

- Place test files alongside the DocType: `doctype/<name>/test_<name>.py`
- Extend `FrappeTestCase` from `frappe.tests.utils`
- Test all lifecycle events: `validate`, `on_submit`, `on_cancel`
- Test edge cases: division by zero, missing required fields, concurrent bookings

## Architecture

### Module Structure

```
real_estate/
├── api/                  # Whitelisted API endpoints
├── patches/              # Database migration patches
├── config/               # Desktop and documentation config
├── public/               # Client-side JS and CSS
├── real_estate/
│   ├── doctype/          # All DocType definitions
│   ├── report/           # Script reports
│   └── page/             # Custom pages
├── templates/            # Portal templates
├── www/                  # Portal pages
├── hooks.py              # App hooks and configuration
├── install.py            # Post-install setup
└── tasks.py              # Scheduled background tasks
```

### Key Workflows

1. **Sales Flow**: Property Unit → Unit Booking → Property Sale Agreement → Sales Invoice → Payment Entry → Cheque
2. **Leasing Flow**: Property Unit → Lease Agreement → Subscription → Rent Invoices
3. **Purchase Flow**: Property Purchase → Property Unit (created/updated) → Purchase Invoice

## Reporting Issues

- Use GitHub Issues with a clear title and reproduction steps
- Include your Frappe/ERPNext version
- Attach error logs from `bench --site <site> show-error-log`

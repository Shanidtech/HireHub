# Contributing to HireHub

Thank you for your interest in contributing to HireHub.

## Local Setup

1. Create and activate a Python 3.12+ virtual environment:
   ```powershell
   python -m venv ..\venv
   ..\venv\Scripts\Activate.ps1
   ```
2. Install dependencies from `HireHub/`:
   ```powershell
   pip install -r requirements.txt
   ```
3. Copy `.env.example` to `.env`, configure your local MySQL 8 database credentials, and apply migrations:
   ```powershell
   Copy-Item .env.example .env
   python manage.py migrate
   ```
4. Never commit `.env`, SQL backups (`*.sql`), archives (`*.zip`), or uploaded files under `media/`.

## Running Checks & Tests

Before submitting changes, run:

```powershell
python manage.py check
python manage.py makemigrations --check --dry-run
python manage.py test
```

## Contribution Workflow

1. Create a focused feature or bugfix branch from `main`.
2. Keep changes scoped and preserve existing business rules (`applications/services.py`), role permissions (`accounts/permissions.py`), and the Midnight Neon UI design.
3. Add or update automated tests for any bug fix or new behavior.
4. Open a pull request describing what changed, why, and the test results observed.

## Code Quality Guidelines

* Follow PEP 8 and Django conventions.
* Keep views thin and place shared transactional business rules in service functions.
* Enforce server-side authorization (`@candidate_required`, `@recruiter_required`, `@admin_required`, and company/candidate queryset scoping) on every protected endpoint.
* Never hardcode secrets, credentials, or debug bypasses.

<div align="center">

# ⚡ HireHub

### *Midnight Neon Django Job Portal & Recruitment Management System*

<p>
  <img src="docs/screenshots/homepage.png" alt="HireHub Homepage" width="100%">
</p>

A server-rendered Django MVT recruitment platform connecting job seekers with employers through role-scoped dashboards, transactional application tracking, immutable audit trails, and a Midnight Neon dark interface.

[![Python](https://img.shields.io/badge/Python-3.12%2B%20(3.14%20tested)-A855F7?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/)
[![Django](https://img.shields.io/badge/Django-5.2-7C3AED?style=for-the-badge&logo=django&logoColor=white)](https://www.djangoproject.com/)
[![MySQL](https://img.shields.io/badge/MySQL-8.x-0F9D92?style=for-the-badge&logo=mysql&logoColor=white)](https://www.mysql.com/)
[![Bootstrap](https://img.shields.io/badge/Bootstrap-5.3.3-6D28D9?style=for-the-badge&logo=bootstrap&logoColor=white)](https://getbootstrap.com/)
[![License: MIT](https://img.shields.io/badge/License-MIT-C084FC?style=for-the-badge)](LICENSE)

[Overview](#-project-overview) · [Features](#-key-features) · [Architecture](#%EF%B8%8F-project-architecture) · [Database](#-database-design) · [Installation](#-installation-and-setup) · [Testing](#-running-automated-tests) · [Security](#-security-features)

</div>

---

## 📌 Project Overview

**HireHub** replaces scattered email threads and spreadsheets with a unified, role-based recruitment platform built on **Django 5.2** and **MySQL 8**. It combines a public job discovery portal with dedicated workspaces for **Candidates**, **Recruiters**, and **Platform Administrators**.

Every workflow is backed by server-side authorization, relational integrity constraints (`PROTECT` on history-bearing records), atomic transactions in the service layer, and an append-only status audit trail.

---

## ✨ Key Features

- **Public Job Portal:** Hero keyword and location search, open-role category tiles, multi-criteria filtering (keywords, location, job type, work mode, category, education, salary range overlap, date posted), whitelisted sorting, and filter-preserving pagination.
- **Derived Role-Based Access Control:** Roles (`candidate`, `recruiter`, `admin`) are derived directly from user profile relationships and staff flags in `accounts/permissions.py`.
- **Immutable Audit Trail:** Every application submission and recruiter/candidate status transition writes an immutable `ApplicationStatusHistory` record inside the same database transaction.
- **Resume Snapshotting:** Submitting an application saves an independent snapshot of the chosen or uploaded resume on `JobApplication`, protecting historical applications when candidates edit or delete saved resumes.
- **Midnight Neon UI:** Responsive Bootstrap 5.3.3 interface with custom dark-theme surfaces (`static/css/style.css`, `public.css`, `dashboard.css`), progressive-enhancement JS (`static/js/main.js`), and accessible error pages (`403`, `404`, `500`).

---

## 🎯 Candidate Features

- **Registration & Profile:** Register with account credentials, skills, education, experience, optional profile picture (with live circular preview), and optional `LinkedIn`, `GitHub`, and `Portfolio` links.
- **Multi-Resume Management (`CandidateResume`):** Upload multiple resumes (`PDF`, `DOC`, `DOCX` up to 5 MB), assign custom display names, rename resumes, set a default resume, download, or delete saved resumes.
- **Job Discovery & Bookmarks:** Save and unsave open jobs (`SavedJob`) and browse filtered listings.
- **Applications & Tracking:** Apply using a saved default resume or upload a job-specific resume (with options to save to profile / set as default), withdraw eligible applications (`Submitted` / `Reviewing`), and track status history timelines.
- **Interviews:** View scheduled, rescheduled, completed, and cancelled interviews with meeting links or offline locations.

---

## 🏢 Recruiter Features

- **Company & Recruiter Profile:** Register a company (unique case-insensitive name enforcement) with optional logo (`PNG`/`JPG` up to 2 MB) and manage company details.
- **Job Management:** Create draft jobs, publish directly, edit, close, reopen (blocked if deadline has passed), or delete jobs without applications (`PROTECT` prevents deleting jobs with existing applications).
- **Inline Category Creation:** Add new `JobCategory` entries via an AJAX modal (`recruiter/categories/create/`) while creating a job.
- **Applicant Review & Status Workflow:** Filter company-scoped applicants by job, status, or keyword; download application resume snapshots; transition statuses (`Reviewing`, `Shortlisted`, `Accepted`, `Rejected`) with optional notes.
- **Interview Scheduling & Statistics:** Schedule online/offline interviews for `Reviewing` or `Shortlisted` applications, reschedule (tracking `previous_scheduled_at` and `reschedule_count`), mark complete, cancel, and view company-scoped recruitment statistics.

---

## 🛡️ Admin Features

HireHub includes a custom staff-only administration portal at **`/manage/`** alongside Django's built-in admin at **`/django-admin/`**:

- **Platform Overview:** Real-time ORM counts for candidates, recruiters, companies, jobs, open jobs, applications, upcoming interviews, status breakdowns, and recent activity.
- **People & Companies:** Search and filter candidates and recruiters, activate/deactivate user accounts (cannot deactivate self or staff), and edit or delete unprotected companies.
- **Jobs, Categories & Applications:** Filter and manage jobs (edit, publish/close, delete if unprotected), full CRUD for `JobCategory`, and read-only inspection of applications, interviews, and `ApplicationStatusHistory`.

---

## 🧰 Technology Stack

| Layer | Technology |
|---|---|
| **Language** | Python 3.12+ (verified on Python `3.14.6`) |
| **Web Framework** | Django `>=5.2,<5.3` (`5.2.18`) |
| **Database** | MySQL 8.x via `mysqlclient >=2.2,<2.3` |
| **Frontend** | Django Templates, Bootstrap `5.3.3` & Bootstrap Icons `1.11.3` (CDN with SRI), Google Fonts (`DM Sans`, `Space Grotesk`), Vanilla JS |
| **Media & Validation** | Pillow `>=10.4,<12` (image decoding & verification) |
| **Static Files** | WhiteNoise `>=6.7,<7` (`CompressedManifestStaticFilesStorage` when `DEBUG=False`) |
| **Configuration** | `python-dotenv >=1.0,<2` |
| **Testing** | Django `TestCase` (`110` automated tests on MySQL) |

---

## 🖼️ Project Screenshots

> Screenshots are not yet committed to `static/images/`. Add your captured screenshots there and update the table below when ready.

| Public Portal (Midnight Neon) | Candidate Dashboard |
| :---: | :---: |
| *Screenshot placeholder — `static/images/public-home.png`* | *Screenshot placeholder — `static/images/candidate-dashboard.png`* |

| Recruiter Applicant Review | Custom Admin Portal (`/manage/`) |
| :---: | :---: |
| *Screenshot placeholder — `static/images/recruiter-applicants.png`* | *Screenshot placeholder — `static/images/admin-overview.png`* |

---

## 🏗️ Project Architecture

HireHub follows Django's **Model-View-Template (MVT)** architecture with a dedicated service layer (`applications/services.py`) for transactional application workflows and centralized authorization helpers (`accounts/permissions.py`).

```mermaid
flowchart LR
    Client["Browser (Bootstrap 5.3 + Midnight Neon)"] --> URLs["config/urls.py"]
    URLs --> Public["jobs (Public Portal)"]
    URLs --> Auth["accounts (Login / Register / RBAC)"]
    URLs --> Cand["candidates & applications (Candidate Flows)"]
    URLs --> Rec["companies, jobs, applications, interviews (Recruiter Flows)"]
    URLs --> Adm["dashboard (/manage/ Admin Portal)"]
    Cand --> Services["applications/services.py (Atomic Rules)"]
    Rec --> Services
    Services --> DB[("MySQL 8")]
    Public --> DB
    Adm --> DB
```

---

## 📁 Folder Structure

```text
HireHub/
├── manage.py
├── requirements.txt
├── .env.example
├── .gitignore
├── README.md
├── CONTRIBUTING.md
├── LICENSE
├── config/                 # Project settings, root URLs, WSGI/ASGI
├── core/                   # Upload/URL validators, private file streamer, context processor,
│   │                       # error views (403/404/500), test factories, seed_demo command
├── accounts/               # Authentication, candidate/recruiter registration, role decorators
├── candidates/             # CandidateProfile, CandidateResume, profile/picture/resume/saved-jobs views
├── companies/              # Company, RecruiterProfile, company profile & logo views
├── jobs/                   # JobCategory, Job, public search/filter, recruiter CRUD, category_create
├── applications/           # JobApplication, SavedJob, ApplicationStatusHistory, services.py
├── interviews/             # Interview model, scheduling/rescheduling/completion/cancellation
├── dashboard/              # Role dashboards, recruiter statistics, custom admin portal (/manage/)
├── templates/              # base.html, dashboard_base.html, public/, accounts/, candidate/,
│                           # recruiter/, admin_dashboard/, errors/, includes/
├── static/                 # css/style.css, public.css, dashboard.css; js/main.js
└── media/                  # Runtime uploads (git-ignored; .gitkeep files preserved)
```

---

## 🗄️ Database Design

```mermaid
erDiagram
    User ||--o| CandidateProfile : "one-to-one"
    User ||--o| RecruiterProfile : "one-to-one"
    CandidateProfile ||--o{ CandidateResume : "manages"
    Company ||--o{ RecruiterProfile : employs
    Company ||--o{ Job : posts
    JobCategory ||--o{ Job : classifies
    CandidateProfile ||--o{ JobApplication : submits
    Job ||--o{ JobApplication : receives
    CandidateProfile ||--o{ SavedJob : saves
    Job ||--o{ SavedJob : "saved as"
    JobApplication ||--o{ Interview : "has rounds"
    JobApplication ||--o{ ApplicationStatusHistory : logs
    User ||--o{ Job : created_by
    User ||--o{ Interview : scheduled_by
    User ||--o{ ApplicationStatusHistory : changed_by
```

<details>
<summary><strong>View Integrity Constraints, Deletion Rules & Status Transitions</strong></summary>

- **Unique Constraints:** `(candidate, job)` on `JobApplication` and `SavedJob`; unique `Company.name`, `JobCategory.name`, and `JobCategory.slug`.
- **Check Constraints:** `Job.minimum_salary <= Job.maximum_salary` (when both are set) and `Job.vacancies >= 1`.
- **Deletion Protection (`PROTECT`):** `Company -> Job / RecruiterProfile`, `JobCategory -> Job`, `CandidateProfile -> JobApplication`, `Job -> JobApplication`, and `JobApplication -> Interview / ApplicationStatusHistory` all use `on_delete=models.PROTECT`.
- **Application Status Rules:** `Submitted -> Reviewing / Shortlisted / Rejected`; `Reviewing -> Shortlisted / Rejected`; `Shortlisted -> Reviewing / Accepted / Rejected`; `Rejected -> Reviewing`; `Accepted` and `Withdrawn` are final. Candidates may withdraw only from `Submitted` or `Reviewing`.
- **Job Status Rules:** `Draft -> Published / Closed`; `Published -> Closed`; `Closed -> Published` (blocked if `application_deadline` has passed).
- **Interview Rules:** `Scheduled -> Rescheduled` (on time change) `-> Completed / Cancelled`. Online interviews require `meeting_link`; offline interviews require `location`.

</details>

---

## ⚙️ Installation and Setup

1. **Navigate to the project root** (the directory containing `manage.py`):
   ```powershell
   cd HireHub
   ```
2. **Create and activate a Python virtual environment:**
   ```powershell
   python -m venv ..\venv
   ..\venv\Scripts\Activate.ps1
   ```
   *(If PowerShell blocks script activation, run `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` or use `..\venv\Scripts\activate.bat` in Command Prompt.)*
3. **Install Python dependencies:**
   ```powershell
   python -m pip install --upgrade pip
   pip install -r requirements.txt
   ```
4. **Create `.env` from `.env.example`:**
   ```powershell
   Copy-Item .env.example .env
   ```

---

## 🔐 Environment Variables

Configure `HireHub/.env` based on `.env.example` (never commit `.env`):

| Variable | Required | Description |
|---|---|---|
| `SECRET_KEY` | Yes | Django secret key (`python -c "from django.core.management.utils import get_random_secret_key as g; print(g())"`) |
| `DEBUG` | Yes | `True` for local development, `False` in production |
| `ALLOWED_HOSTS` | Yes | Comma-separated hostnames (e.g. `127.0.0.1,localhost`) |
| `CSRF_TRUSTED_ORIGINS` | Prod | Comma-separated `https://...` origins behind HTTPS |
| `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_HOST`, `DB_PORT` | Yes | MySQL 8 connection settings (`config/settings.py` has no SQLite fallback) |
| `SECURE_SSL_REDIRECT` | Prod | Set `True` behind HTTPS when `DEBUG=False` (also enables HSTS) |
| `TIME_ZONE`, `MEDIA_ROOT` | No | Optional overrides (defaults: `Asia/Kolkata`, `HireHub/media`) |

---

## 🛢️ Database Configuration

Create the MySQL 8 database and grant privileges (including `test_<DB_NAME>` for Django's test runner):

```sql
CREATE DATABASE hirehub_db CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE USER 'hirehub_user'@'localhost' IDENTIFIED BY 'choose-a-strong-password';
GRANT ALL PRIVILEGES ON hirehub_db.* TO 'hirehub_user'@'localhost';
GRANT ALL PRIVILEGES ON `test\_hirehub_db`.* TO 'hirehub_user'@'localhost';
FLUSH PRIVILEGES;
```

Update `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_HOST`, and `DB_PORT` in `HireHub/.env` to match.

---

## 🔄 Database Migrations

Migration files are already included in `companies`, `jobs`, `candidates`, `applications`, and `interviews`. Apply them to your MySQL database:

```powershell
python manage.py migrate
```

Verify migration state at any time:

```powershell
python manage.py showmigrations
python manage.py makemigrations --check --dry-run
```

---

## 🚀 Running the Development Server

1. **Create an administrator account** (works for both `/manage/` and `/django-admin/`):
   ```powershell
   python manage.py createsuperuser
   ```
2. **Optional — load fictional demo data** (idempotent):
   ```powershell
   python manage.py seed_demo --password "Pick-A-Strong-Password-1"
   ```
3. **Start the server:**
   ```powershell
   python manage.py runserver
   ```
   Open `http://127.0.0.1:8000/` in your browser.

---

## 🧪 Running Automated Tests

Run Django checks, dependency verification, and the full automated test suite (uses an isolated temporary `test_<DB_NAME>` database):

```powershell
python manage.py check
python manage.py makemigrations --check --dry-run
python manage.py showmigrations
python manage.py test
python -m pip check
```

For production readiness checks (`DEBUG=False`):

```powershell
$env:DEBUG='False'; python manage.py check --deploy
```

---

## 🔒 Security Features

- **Request & Session Hardening:** CSRF protection on all forms, POST-only state-changing routes, `HttpOnly` & `SameSite=Lax` cookies, `X_FRAME_OPTIONS = "DENY"`, and `SECURE_*` HTTPS/HSTS controls when `DEBUG=False`.
- **Server-Side RBAC & IDOR Prevention:** Role decorators (`candidate_required`, `recruiter_required`, `admin_required`) and strict company/candidate queryset scoping across views.
- **Validated File Uploads:** Extension allow-lists, size caps (5 MB resumes, 2 MB logos/profile pictures), non-empty checks, magic-byte & ZIP/XML validation for resumes, Pillow image decoding for logos/avatars, and randomized UUID upload paths.
- **Private Media Delivery:** Resumes and candidate profile pictures are not exposed via a public `/media/` URL; permission-checked views serve them with `X-Content-Type-Options: nosniff` and `Cache-Control: private, no-store`.
- **Redirect & Frontend Safety:** Open-redirect validation via `url_has_allowed_host_and_scheme`, Django template auto-escaping, whitelisted query sorting, and Subresource Integrity (SRI) hashes on Bootstrap CDN assets.

<details>
<summary><strong>Known Limitations (Before Production Scale)</strong></summary>

- No antivirus/malware scanning on uploaded files.
- No login rate-limiting/lockout middleware (`django-axes` or reverse-proxy throttling recommended).
- No email verification, password-reset email flow, or email notifications.
- One company per recruiter registration (additional recruiters for an existing company are linked by an admin).

</details>

---

## 🗺️ Project Roadmap

- [ ] Email notifications for application status updates and interview invites
- [ ] Password reset and email verification workflows
- [ ] Login rate limiting / brute-force protection
- [ ] Cloud object storage (e.g., S3-compatible) option for `MEDIA_ROOT`
- [ ] CSV/Excel export for recruiter applicant pipelines

---

## 🤝 Contributing

Contributions are welcome! Please read [CONTRIBUTING.md](CONTRIBUTING.md) for local setup, coding standards, and pull request guidelines.

---

## 📄 License

This project is licensed under the **MIT License** — see the [LICENSE](LICENSE) file for details.

---

## 👨‍💻 Author / Developer

**Muhammed Shanid**


# Stark Technology — Quotation & Order Management System

A self-hosted web application for managing clients' orders, BOM (Bill of Materials),
and automated quotation-offer generation in Word format.

- **Backend:** FastAPI (Python 3.12) + PostgreSQL
- **Frontend:** React + Vite + TailwindCSS
- **Auth:** Local accounts + optional Microsoft 365 SSO (Entra ID)
- **Email:** Microsoft Graph API (sends as a shared Sales mailbox)
- **Deployment:** Docker Compose (4 containers on one VPS)

## Features

- 3 roles — **Admin**, **Procurement**, **Sales**
- Order creation with mandatory client info
- BOM grid matching the `BOM Template.xlsx` columns + Excel import
- 5-stage workflow per order: **BOM → Send Offer → Approval → Delivery → Invoice**
- Orders list with filters: client name, status, free text
- Dashboard with dynamic filters and charts (status, stages, monthly volume, top clients)
- Automated quotation document (Word) generation:
    - Reference `ST-QO-XXXX-YYYY` starting at 1001
    - Filename `QO-XXXX-YYYY-Subject.docx`
    - Terms & Conditions picked by Sales from admin-configurable choices
- Download or email the quotation directly from the app (Graph attachment)
- Admin panel to customize terms, BOM columns, email template, Word template, and users

## Deployment

See [`DEPLOYMENT.md`](./DEPLOYMENT.md) for step-by-step VPS instructions.

Quick start for evaluation:

```bash
cp .env.example .env
# edit .env and set at minimum:
#   POSTGRES_PASSWORD, JWT_SECRET, ADMIN_BOOTSTRAP_PASSWORD
docker compose up -d --build
```

Then open `http://<your-vps>:80` and log in as the admin email/password you set
in `.env`.

## Project structure

```
stark-quotation-system/
├── docker-compose.yml
├── .env.example
├── nginx/nginx.conf              # reverse proxy  (/ → frontend, /api → backend)
├── backend/                      # FastAPI service
│   ├── Dockerfile
│   ├── entrypoint.sh             # runs migrations + bootstrap, then uvicorn
│   ├── requirements.txt
│   ├── alembic.ini
│   └── app/
│       ├── main.py               # FastAPI entry
│       ├── config.py             # env-driven settings
│       ├── database.py
│       ├── bootstrap.py          # seeds admin + defaults
│       ├── defaults.py
│       ├── models/               # SQLAlchemy ORM
│       ├── schemas/              # Pydantic
│       ├── api/                  # route modules
│       ├── services/             # auth, msal, email (Graph), quotation_generator
│       ├── templates/            # quotation_template.docx (editable via UI)
│       └── alembic/              # migrations
└── frontend/                     # React SPA
    ├── Dockerfile
    ├── package.json
    ├── vite.config.js
    ├── tailwind.config.js
    └── src/
        ├── App.jsx
        ├── api/client.js
        ├── context/AuthContext.jsx
        └── pages/                # Login, Dashboard, Orders, OrderDetail, Admin, SSOLanding
```

## Upgrading

```bash
git pull
docker compose up -d --build
# migrations run automatically on backend startup
```

## License

Internal Stark Technology use only.

"""FastAPI application entry point."""
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import settings
from app.api import auth, users, orders, quotations, dashboard, admin, bom, roles

app = FastAPI(
    title="Stark Technology — Quotation & Order System",
    version="1.0.0",
    description="Web application for managing orders, BOMs and quotations.",
)

# CORS — the nginx proxy puts api + frontend on the same origin, but we still
# allow the configured FRONTEND_ORIGIN and wildcard subpaths for flexibility.
origins = [o.strip() for o in settings.FRONTEND_ORIGIN.split(",") if o.strip()]
if not origins:
    origins = ["*"]

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_origin_regex=".*" if "*" in origins else None,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/healthz")
def healthz():
    return {"status": "ok", "service": "stark-quotation-backend"}


@app.get("/config")
def public_config():
    """Public-facing configuration for the frontend to bootstrap from."""
    return {
        "company_name": settings.COMPANY_NAME,
        "company_website": settings.COMPANY_WEBSITE,
        "m365_enabled": settings.m365_enabled,
        "graph_mail_enabled": settings.graph_mail_enabled,
    }


# Mount routers
app.include_router(auth.router)
app.include_router(users.router)
app.include_router(orders.router)
app.include_router(quotations.router)
app.include_router(dashboard.router)
app.include_router(admin.router)
app.include_router(roles.router)
app.include_router(bom.router)

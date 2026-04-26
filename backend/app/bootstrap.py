"""First-run bootstrap: seed admin user + all default settings + system roles.

v1.4: system roles (admin/procurement/sales) are created by migration 0002.
This bootstrap merely resolves the admin role id and attaches the first
admin user to it. It also seeds the v1.4 `bank_details` + `company_signature`
settings so the quotation & email output have sensible values on day one.
"""
from app.database import SessionLocal
from app.models import (
    User, Role, RolePermission, AppSetting, QuotationCounter,
    PERMISSION_CATALOGUE, PERMISSION_KEYS, SYSTEM_ROLE_PERMISSIONS,
)
from app.services.auth_service import hash_password
from app.config import settings
from app.defaults import (
    DEFAULT_TERMS_CHOICES, DEFAULT_BOM_COLUMNS,
    DEFAULT_EMAIL_TEMPLATE, DEFAULT_GENERAL,
    DEFAULT_BANK_DETAILS, DEFAULT_COMPANY_SIGNATURE,
)


# ─────────────────────────────────────────────────────────────────────────────
# Roles
# ─────────────────────────────────────────────────────────────────────────────
SYSTEM_ROLE_METADATA = {
    "admin":       ("Admin",       "Full system access — manages users, roles, and settings.",       True),
    "procurement": ("Procurement", "Maintains orders and BOM items.",                                 False),
    "sales":       ("Sales",       "Generates, downloads, and sends quotation offers to clients.",   False),
}


def ensure_system_roles(db):
    """Idempotently ensure the three system roles exist and have all their
    default permissions (adds new permissions introduced by a later version
    without clobbering admin edits to non-default roles).
    """
    for key, (name, description, is_admin) in SYSTEM_ROLE_METADATA.items():
        role = db.query(Role).filter(Role.key == key).first()
        if not role:
            role = Role(
                key=key, name=name, description=description,
                is_system=True, is_admin=is_admin,
            )
            db.add(role)
            db.flush()
            print(f"[bootstrap] created system role: {key}")
        # Ensure this system role has all its default perms. We don't remove
        # permissions that an admin has added manually — only add the missing
        # defaults so new permission keys introduced in later versions appear.
        existing = {p.permission_key for p in role.permissions}
        want = SYSTEM_ROLE_PERMISSIONS.get(key, set())
        for missing in want - existing:
            db.add(RolePermission(role_id=role.id, permission_key=missing))
    db.commit()


def _admin_role_id(db) -> int:
    r = db.query(Role).filter(Role.key == "admin").first()
    if not r:
        raise RuntimeError("Admin role missing after ensure_system_roles()")
    return r.id


def ensure_admin(db):
    existing = db.query(User).filter(User.email == settings.ADMIN_BOOTSTRAP_EMAIL).first()
    if existing:
        print(f"[bootstrap] admin '{settings.ADMIN_BOOTSTRAP_EMAIL}' already exists")
        return
    admin = User(
        email=settings.ADMIN_BOOTSTRAP_EMAIL,
        full_name="System Administrator",
        hashed_password=hash_password(settings.ADMIN_BOOTSTRAP_PASSWORD),
        role_id=_admin_role_id(db),
        is_active=True,
        is_m365=False,
    )
    db.add(admin)
    db.commit()
    print(f"[bootstrap] admin user created: {admin.email}")


# ─────────────────────────────────────────────────────────────────────────────
# Settings
# ─────────────────────────────────────────────────────────────────────────────
def ensure_setting(db, key: str, value):
    if db.query(AppSetting).filter(AppSetting.key == key).first():
        return
    db.add(AppSetting(key=key, value=value))


def merge_setting_keys(db, key: str, defaults: dict, *, replace_placeholders: bool = False):
    """Upgrade helper: if a setting row already exists from a prior version,
    add any keys present in `defaults` that are missing from the stored value.

    When `replace_placeholders=True`, also overwrite fields whose stored value
    starts with "[" (the v1.4 seeding convention for not-yet-filled values).
    This lets v1.4 upgrade a v1.3.x system that had placeholder bank details to
    the authoritative Stark CIB account info without wiping admin edits.
    """
    row = db.query(AppSetting).filter(AppSetting.key == key).first()
    if not row:
        db.add(AppSetting(key=key, value=defaults))
        return
    val = row.value if isinstance(row.value, dict) else {}
    changed = False
    for k, v in defaults.items():
        if k not in val:
            val[k] = v
            changed = True
        elif replace_placeholders and isinstance(val.get(k), str) and val[k].startswith("["):
            val[k] = v
            changed = True
    if changed:
        row.value = val
        # SQLAlchemy JSONB change tracking requires a mutation flag on some versions
        from sqlalchemy.orm.attributes import flag_modified
        flag_modified(row, "value")


def ensure_settings(db):
    ensure_setting(db, "terms_choices",      DEFAULT_TERMS_CHOICES)
    ensure_setting(db, "bom_columns",        DEFAULT_BOM_COLUMNS)
    ensure_setting(db, "email_template",     DEFAULT_EMAIL_TEMPLATE)
    # bank_details + company_signature get merged (not just created) so v1.3.x
    # installs inherit the v1.4 dual-currency fields and real social URLs.
    merge_setting_keys(db, "bank_details",       DEFAULT_BANK_DETAILS,
                       replace_placeholders=True)
    merge_setting_keys(db, "company_signature",  DEFAULT_COMPANY_SIGNATURE,
                       replace_placeholders=True)
    for k, v in DEFAULT_GENERAL.items():
        ensure_setting(db, k, v)
    db.commit()
    print("[bootstrap] default settings seeded / merged")


def ensure_counter(db):
    if not db.query(QuotationCounter).filter(QuotationCounter.id == 1).first():
        db.add(QuotationCounter(id=1, next_number=1001))
        db.commit()
        print("[bootstrap] quotation counter initialized at 1001")


def main():
    db = SessionLocal()
    try:
        ensure_system_roles(db)
        ensure_admin(db)
        ensure_settings(db)
        ensure_counter(db)
    finally:
        db.close()


if __name__ == "__main__":
    main()

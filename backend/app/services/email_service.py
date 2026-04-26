"""Send emails via Microsoft Graph /sendMail as the configured Sales mailbox.

Requires:
  - Entra ID app registration with application permission "Mail.Send"
  - Admin consent granted
  - GRAPH_SENDER_UPN set to the mailbox to send from

v1.4: the caller can pass a list of extra `inline_attachments` (each a dict
shaped like a Graph fileAttachment with `contentId` + `isInline=true`) so the
signature block can embed the Stark logo at `cid:stark-logo`.
"""
import base64
import httpx
from typing import Iterable
from app.config import settings
from app.services.msal_auth import acquire_app_token_for_graph


def send_quotation_email(
    to_recipients: Iterable[str],
    cc_recipients: Iterable[str],
    subject: str,
    body_html: str,
    attachment_path: str,
    attachment_name: str,
    inline_attachments: list[dict] | None = None,
) -> dict:
    if not settings.graph_mail_enabled:
        raise RuntimeError(
            "Graph mail not configured: set M365_TENANT_ID/CLIENT_ID/CLIENT_SECRET and GRAPH_SENDER_UPN"
        )

    token = acquire_app_token_for_graph()

    with open(attachment_path, "rb") as f:
        attachment_b64 = base64.b64encode(f.read()).decode("ascii")

    attachments: list[dict] = [{
        "@odata.type": "#microsoft.graph.fileAttachment",
        "name": attachment_name,
        "contentType": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        "contentBytes": attachment_b64,
    }]
    if inline_attachments:
        attachments.extend(inline_attachments)

    message = {
        "message": {
            "subject": subject,
            "body": {"contentType": "HTML", "content": body_html},
            "toRecipients":  [{"emailAddress": {"address": a}} for a in to_recipients if a],
            "ccRecipients":  [{"emailAddress": {"address": a}} for a in cc_recipients if a],
            "attachments": attachments,
        },
        "saveToSentItems": True,
    }

    url = f"https://graph.microsoft.com/v1.0/users/{settings.GRAPH_SENDER_UPN}/sendMail"
    with httpx.Client(timeout=60.0) as client:
        r = client.post(url, headers={"Authorization": f"Bearer {token}"}, json=message)
    if r.status_code >= 300:
        raise RuntimeError(f"Graph sendMail failed {r.status_code}: {r.text}")
    return {"status": "sent", "http_status": r.status_code}

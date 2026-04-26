"""M365 / Entra ID SSO using MSAL confidential client (auth-code flow)."""
import msal
from app.config import settings


def _authority() -> str:
    return f"https://login.microsoftonline.com/{settings.M365_TENANT_ID}"


def build_msal_client() -> msal.ConfidentialClientApplication:
    return msal.ConfidentialClientApplication(
        client_id=settings.M365_CLIENT_ID,
        client_credential=settings.M365_CLIENT_SECRET,
        authority=_authority(),
    )


def get_auth_url(state: str) -> str:
    client = build_msal_client()
    return client.get_authorization_request_url(
        scopes=["User.Read"],
        redirect_uri=settings.M365_REDIRECT_URI,
        state=state,
    )


def acquire_token_by_code(code: str) -> dict:
    client = build_msal_client()
    return client.acquire_token_by_authorization_code(
        code=code,
        scopes=["User.Read"],
        redirect_uri=settings.M365_REDIRECT_URI,
    )


def acquire_app_token_for_graph() -> str:
    """App-only token for Microsoft Graph (used by email service).
       Requires Mail.Send application permission granted admin consent.
    """
    client = build_msal_client()
    result = client.acquire_token_for_client(scopes=["https://graph.microsoft.com/.default"])
    if "access_token" not in result:
        raise RuntimeError(f"Graph app-token failed: {result.get('error_description', result)}")
    return result["access_token"]

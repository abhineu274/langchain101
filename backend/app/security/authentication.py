import jwt

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jwt import PyJWKClient

from app.config.settings import settings


bearer_scheme = HTTPBearer(auto_error=False)

TENANT_ID = settings.azure_tenant_id

ISSUER = (
    f"https://login.microsoftonline.com/"
    f"{TENANT_ID}/v2.0"
)

JWKS_URL = (
    f"https://login.microsoftonline.com/"
    f"{TENANT_ID}/discovery/v2.0/keys"
)

jwks_client = PyJWKClient(
    JWKS_URL,
    cache_keys=True,
    lifespan=3600,
    timeout=10,
)


def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(bearer_scheme),
) -> dict:

    unauthorized = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid or missing authentication token.",
        headers={"WWW-Authenticate": "Bearer"},
    )

    if credentials is None:
        raise unauthorized

    try:
        signing_key = jwks_client.get_signing_key_from_jwt(
            credentials.credentials
        )

        claims = jwt.decode(
            credentials.credentials,
            signing_key.key,
            algorithms=["RS256"],
            audience=settings.azure_api_audience,
            issuer=ISSUER,
            leeway=60,
            options={
                "require": ["exp", "iat", "nbf", "iss", "aud"],
            },
        )

        if claims.get("tid") != TENANT_ID:
            raise unauthorized

        user_id = claims.get("oid") or claims.get("sub")

        if not user_id:
            raise unauthorized

        return {
            "user_id": user_id,
            "tenant_id": claims["tid"],
            "roles": claims.get("roles", []),
            "scopes": claims.get("scp", "").split(),
        }

    except jwt.PyJWTError:
        raise unauthorized
    except Exception:
        raise unauthorized
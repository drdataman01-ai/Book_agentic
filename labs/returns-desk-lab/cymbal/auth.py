"""Check customers' access tokens for the deployed MCP servers.

Cymbal's identity provider signs a token when a customer signs in to chat.
A deployed server accepts a request only if the token was signed by that
provider, for this server, and has not expired. Local runs over stdio need
none of this, so the settings come from the environment.
"""
import os

import jwt
from mcp.server.auth.provider import AccessToken
from mcp.server.auth.settings import AuthSettings


class CustomerTokenVerifier:
    """Accept a token only if Cymbal's identity provider signed it for this server."""

    def __init__(self, keys: jwt.PyJWKClient, issuer: str, audience: str):
        self.keys, self.issuer, self.audience = keys, issuer, audience

    async def verify_token(self, token: str) -> AccessToken | None:
        try:
            key = self.keys.get_signing_key_from_jwt(token).key
            claims = jwt.decode(token, key, algorithms=["RS256"],
                                audience=self.audience, issuer=self.issuer)
        except jwt.PyJWTError:
            return None                 # unsigned, expired or meant for someone else
        return AccessToken(token=token, client_id=claims.get("azp", "chat"),
                           scopes=claims.get("scope", "").split(),
                           expires_at=claims.get("exp"), subject=claims["sub"],
                           resource=self.audience, claims=claims)


def deployed_auth() -> tuple[CustomerTokenVerifier | None, AuthSettings | None]:
    """The verifier and settings for a deployed server; (None, None) locally."""
    jwks_url = os.environ.get("CYMBAL_JWKS_URL")
    if not jwks_url:
        return None, None
    issuer, server_url = os.environ["CYMBAL_TOKEN_ISSUER"], os.environ["CYMBAL_SERVER_URL"]
    verifier = CustomerTokenVerifier(jwt.PyJWKClient(jwks_url), issuer, server_url)
    return verifier, AuthSettings(issuer_url=issuer, resource_server_url=server_url,
                                  validate_token_resource=True)

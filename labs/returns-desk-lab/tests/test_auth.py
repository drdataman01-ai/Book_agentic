"""The deployed servers' token check, with a key pair made for the test."""
import asyncio
import time

import jwt
from cryptography.hazmat.primitives.asymmetric import rsa

from cymbal.auth import CustomerTokenVerifier

PRIVATE = rsa.generate_private_key(public_exponent=65537, key_size=2048)
ISSUER, SERVER = "https://login.cymbal.example", "https://returns.cymbal.example"


class Keys:                                  # stands in for the provider's key list
    def get_signing_key_from_jwt(self, token):
        return type("Key", (), {"key": PRIVATE.public_key()})


def token(**changes):
    claims = {"sub": "C-1042", "iss": ISSUER, "aud": SERVER, "exp": int(time.time()) + 600}
    return jwt.encode({**claims, **changes}, PRIVATE, algorithm="RS256")


def verify(t):
    return asyncio.run(CustomerTokenVerifier(Keys(), ISSUER, SERVER).verify_token(t))


def test_valid_token_names_the_customer():
    assert verify(token()).subject == "C-1042"


def test_token_for_another_server_is_refused():
    assert verify(token(aud="https://orders.cymbal.example")) is None


def test_expired_token_is_refused():
    assert verify(token(exp=int(time.time()) - 1)) is None

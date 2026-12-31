"""Local fixture tokens or offline verification of a signed API access token."""

import hashlib
import json
import os
from pathlib import Path

import jwt
from fastapi import HTTPException


def principal(token):
    if "." not in token:
        return hashlib.sha256(token.encode()).hexdigest(), None
    issuer, audience, key = [
        os.getenv(k) for k in ("OIDC_ISSUER", "OIDC_AUDIENCE", "OIDC_PUBLIC_KEY_FILE")
    ]
    if not issuer or not audience or not key:
        raise HTTPException(401)
    try:
        claims = jwt.decode(
            token,
            Path(key).read_bytes(),
            algorithms=["RS256"],
            issuer=issuer,
            audience=audience,
            options={"require": ["sub", "iat", "exp", "iss", "aud"], "strict_aud": True},
        )
        if not claims["sub"] or type(claims["exp"]) is not int:
            raise HTTPException(401)
    except (jwt.PyJWTError, TypeError, ValueError, OSError):
        raise HTTPException(401) from None
    subject = json.dumps([issuer, claims["sub"]]).encode()
    return "oidc:" + hashlib.sha256(subject).hexdigest(), claims["exp"]

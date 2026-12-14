"""Finds out which user is making a request.

The browser signs the user in with Firebase (Google, GitHub, ...) and gets a token: a short
text signed by Google that says who the user is. It is sent with every request:

    Authorization: Bearer <token>

Nobody can forge or change a token without breaking its signature, so once the signature
is checked we can trust the user ID inside it. The app never sees or stores a password.
"""

import logging
import re
from typing import Annotated

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from google.auth.exceptions import TransportError
from google.auth.transport.requests import Request
from google.oauth2 import id_token

from app import config

logger = logging.getLogger(__name__)

read_token = HTTPBearer(auto_error=False)  # gives None when no token was sent


def get_token(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(read_token)],
) -> dict:
    """Check the token and return what it says about the user (ID, email, ...)."""
    if not config.FIREBASE_PROJECT_ID:
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            "Sign-in is not set up: FIREBASE_PROJECT_ID is missing from backend/.env.",
        )
    if credentials is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Please sign in first.")

    try:
        # Checks the signature, the expiry time, and that the token was made for this app.
        return id_token.verify_firebase_token(
            credentials.credentials,
            Request(),
            audience=config.FIREBASE_PROJECT_ID,
            clock_skew_in_seconds=10,  # computer clocks are never exactly in sync
        )
    except TransportError as error:  # could not download Google's public keys
        logger.warning("Could not check a token: %s", error)
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            "Could not check your sign-in. Please check the internet connection and try again.",
        ) from error
    except Exception as error:
        logger.info("Rejected a token: %s", type(error).__name__)
        raise HTTPException(
            status.HTTP_401_UNAUTHORIZED, "Your sign-in has expired. Please sign in again."
        ) from error


Token = Annotated[dict, Depends(get_token)]


def get_user_id(token: Token) -> str:
    """Return the ID of the signed-in user."""
    user_id = token["sub"]
    # The ID becomes a folder name, so accept only letters and digits (what Firebase uses).
    if not re.fullmatch(r"[A-Za-z0-9]{1,128}", user_id):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "This account can't be used.")
    return user_id


# An endpoint with a `user_id: UserId` parameter only runs for signed-in users.
UserId = Annotated[str, Depends(get_user_id)]


def is_owner(token: dict) -> bool:
    """The owner is whoever signs in with OWNER_EMAIL.

    The email must be verified. Otherwise anybody could create a password account with the
    owner's address and see all users.
    """
    email = token.get("email", "").lower()
    is_verified = token.get("email_verified") is True
    return is_verified and bool(config.OWNER_EMAIL) and email == config.OWNER_EMAIL


def check_owner(token: Token) -> None:
    if not is_owner(token):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Only the owner of this app can see this.")


OwnerOnly = Depends(check_owner)

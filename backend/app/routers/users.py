"""HTTP endpoints for user profiles, and the list of users for the owner of the app."""

from datetime import date

from fastapi import APIRouter, HTTPException, status

from app import config
from app.auth import OwnerOnly, Token, UserId, is_owner
from app.schemas import Me, Person, Profile
from app.services import storage, users

router = APIRouter(prefix="/api", tags=["users"])


@router.get("/me")
def get_me(user_id: UserId, token: Token) -> Me:
    """Who is signed in. `profile` is null until they have filled it in."""
    users.mark_seen(user_id)
    user = users.get_user(user_id)
    return Me(
        profile=Profile(**{key: user[key] for key in Profile.model_fields}) if user else None,
        is_owner=is_owner(token),
        questions_left=users.questions_left(user) if user else config.DAILY_QUESTION_LIMIT,
    )


@router.put("/me")
def save_me(profile: Profile, user_id: UserId, token: Token) -> Me:
    age = users.age_on(profile.birth_date, date.today())
    if not config.MIN_AGE <= age <= 120:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST,
            f"Please check your date of birth. You must be at least {config.MIN_AGE} years old.",
        )
    sign_in_method = token.get("firebase", {}).get("sign_in_provider", "")
    users.save_profile(user_id, token.get("email", ""), sign_in_method, profile)
    return get_me(user_id, token)


@router.get("/users", dependencies=[OwnerOnly])
def get_users() -> list[Person]:
    """Everyone who uses the app. The owner sees an age, not the full date of birth."""
    return [
        Person(
            name=user["name"],
            email=user["email"],
            age=users.age_on(date.fromisoformat(user["birth_date"]), date.today()),
            profession=user["profession"],
            sign_in_method=user["sign_in_method"],
            joined_at=user["joined_at"],
            last_seen_at=user["last_seen_at"],
            document_count=len(storage.list_documents(config.UPLOAD_DIR / user["id"])),
            questions_today=users.questions_today(user),
            questions_total=user["questions_total"],
        )
        for user in users.list_users()
    ]

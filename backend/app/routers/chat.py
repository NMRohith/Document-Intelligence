"""HTTP endpoint for asking questions."""

import logging

from fastapi import APIRouter, HTTPException, status
from google.genai.errors import ClientError, ServerError

from app.auth import UserId
from app.schemas import ChatRequest, ChatResponse
from app.services import answering, users

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/chat", tags=["chat"])


@router.post("")
def ask_question(request: ChatRequest, user_id: UserId) -> ChatResponse:
    user = users.get_user(user_id)
    if user is None:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Please fill in your profile first.")
    if users.questions_left(user) == 0:
        raise HTTPException(
            status.HTTP_429_TOO_MANY_REQUESTS,
            "You have used all your questions for today. Please come back tomorrow.",
        )

    try:
        response = answering.answer_question(user_id, request.question)
        users.count_question(user_id)  # only questions that got a reply count
        return response
    except ServerError as error:  # Gemini is overloaded or down: nothing wrong on our side
        logger.warning("Gemini is unavailable: %s", error)
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            "Gemini is busy right now. Please try again in a minute.",
        ) from error
    except Exception as error:
        if isinstance(error, ClientError) and error.code == 429:
            # The free plan has a limit per minute and a limit per day.
            message = (
                "The daily Gemini limit is used up. Please try again tomorrow."
                if "PerDay" in str(error)
                else "Too many questions at once for the Gemini plan. Please wait a minute."
            )
            raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, message) from error
        logger.exception("Could not answer a question")
        raise HTTPException(
            status.HTTP_502_BAD_GATEWAY,
            "Could not get an answer. Check your API keys, quota and internet connection.",
        ) from error

"""Data shapes sent to and from the API."""

from datetime import date, datetime
from typing import Annotated

from pydantic import BaseModel, StringConstraints


class DocumentInfo(BaseModel):
    id: str
    filename: str
    size_bytes: int
    uploaded_at: datetime
    page_count: int = 0
    chunk_count: int = 0
    image_count: int = 0  # pictures that can be searched and shown
    skipped_images: int = 0  # pictures or scanned pages that could not be read
    indexed: bool = False  # True once its vectors are stored in Pinecone


class Chunk(BaseModel):
    """A small piece of a document. `page` is what makes citations possible later."""

    index: int  # position in the document: 0, 1, 2, ...
    page: int  # page number, starting at 1 (a "part" for Word and text files)
    text: str
    image: int | None = None  # the picture that `text` describes, if it describes one


class ChatRequest(BaseModel):
    question: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=1000)
    ]


class RetrievedChunk(BaseModel):
    """A chunk found for a question. `number` is what [1], [2], ... in the answer refer to."""

    number: int
    document_id: str
    filename: str
    page: int
    chunk_index: int
    text: str
    image: int | None = None
    score: float  # similarity to the question; higher is closer
    relevant: bool  # scored high enough to be given to Gemini
    cited: bool = False  # used in the answer


class ChatResponse(BaseModel):
    answer: str
    found: bool  # False when the documents don't contain the answer
    chunks: list[RetrievedChunk]  # everything retrieved, best match first


ShortText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]


class Profile(BaseModel):
    name: ShortText
    birth_date: date
    profession: ShortText


class Me(BaseModel):
    """The signed-in user."""

    profile: Profile | None
    is_owner: bool
    questions_left: int  # today


class Person(BaseModel):
    """A user, as shown to the owner of the app."""

    name: str
    email: str
    age: int
    profession: str
    sign_in_method: str  # "google.com", "github.com" or "password"
    joined_at: datetime
    last_seen_at: datetime
    document_count: int
    questions_today: int
    questions_total: int

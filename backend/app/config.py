"""App settings. Values come from environment variables or a .env file, with defaults."""

import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

# backend/ folder: relative paths in settings are resolved from here.
BASE_DIR = Path(__file__).resolve().parent.parent

# The website, created by "npm run build".
WEBSITE_DIR = BASE_DIR.parent / "frontend" / "dist"

# Online, point UPLOAD_DIR and USERS_DB to storage that survives a restart.
UPLOAD_DIR = BASE_DIR / os.getenv("UPLOAD_DIR", "uploads")
USERS_DB = BASE_DIR / os.getenv("USERS_DB", "users.db")
MAX_UPLOAD_SIZE_MB = int(os.getenv("MAX_UPLOAD_SIZE_MB", "20"))
MAX_UPLOAD_SIZE_BYTES = MAX_UPLOAD_SIZE_MB * 1024 * 1024
# Per user. The daily limit also stops someone from uploading and deleting over and over.
MAX_DOCUMENTS = int(os.getenv("MAX_DOCUMENTS", "10"))
DAILY_UPLOAD_LIMIT = int(os.getenv("DAILY_UPLOAD_LIMIT", "10"))

# Chunking, measured in characters (1000 characters is roughly 150-200 English words).
CHUNK_SIZE = int(os.getenv("CHUNK_SIZE", "1000"))
CHUNK_OVERLAP = int(os.getenv("CHUNK_OVERLAP", "200"))
# Every chunk uses some Gemini quota. 2000 chunks is roughly 500 full pages.
MAX_CHUNKS = int(os.getenv("MAX_CHUNKS", "2000"))

# Gemini turns text into vectors ("embeddings").
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()
EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "gemini-embedding-001")
EMBEDDING_DIMENSIONS = 768  # must match the Pinecone index

# Pinecone stores the vectors. Each user gets their own namespace (see vector_store.py).
PINECONE_API_KEY = os.getenv("PINECONE_API_KEY", "").strip()
PINECONE_INDEX = os.getenv("PINECONE_INDEX", "ai-knowledge-vault")

# Firebase signs users in (see auth.py). The project ID is not a secret.
FIREBASE_PROJECT_ID = os.getenv("FIREBASE_PROJECT_ID", "").strip()

# Whoever signs in with this email can see the list of users.
OWNER_EMAIL = os.getenv("OWNER_EMAIL", "").strip().lower()
MIN_AGE = int(os.getenv("MIN_AGE", "18"))
# The free Gemini plan allows 500 requests a day for all users together.
DAILY_QUESTION_LIMIT = int(os.getenv("DAILY_QUESTION_LIMIT", "50"))

# Answering questions.
# The lite model answered our test questions as well as the full one, faster and more reliably.
CHAT_MODEL = os.getenv("CHAT_MODEL", "gemini-3.5-flash-lite")
TOP_K = int(os.getenv("TOP_K", "5"))  # how many chunks to retrieve per question
# Chunks scoring below this are ignored. Raise it to refuse more, lower it to refuse less.
# In tests, off-topic questions scored up to 0.56 and answerable ones 0.57 or more. Gemini is
# the second check, so this is set low enough not to block answerable questions.
MIN_RELEVANCE = float(os.getenv("MIN_RELEVANCE", "0.55"))
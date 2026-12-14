# Document Intelligence

Upload PDF, Word, text or Markdown files, ask questions, get answers from Gemini grounded in your documents, with page-level
citations, a "not enough information" fallback, and the passages used shown alongside.

**Stack:** React + TypeScript + Tailwind · FastAPI · Gemini · Pinecone · PyMuPDF · python-docx · Firebase sign-in

## Demo

![Demo: upload a report, ask questions, check the sources](docs/demo.gif)

[Watch it as a video](docs/demo.mp4) (1 minute, no sound), where you can pause and read.

*The answers are real Gemini answers. The people and documents are made up, and waiting times are
shortened.*

## Screenshots

**Every statement has a citation.** Clicking one opens the passage it came from.

![An answer with citations, next to the passage it is based on](docs/chat.png)

**It doesn't guess.** If the documents don't have the answer, the app says so.

![The app says that it could not find the answer](docs/not-found.png)

| Charts from the numbers in a document | Upload |
|---|---|
| ![An answer with a bar chart](docs/chart.png) | ![Upload page](docs/upload.png) |
| **Documents, with the text that was read** | **Home** |
| ![Documents page](docs/documents.png) | ![Home page](docs/home.png) |
| **Sign-in with Google, GitHub or email** | **People page, only for the owner** |
| ![Sign-in page](docs/sign-in.png) | ![People page](docs/people.png) |

## How it works

```
Upload   file -> text, tables, pictures -> chunks -> Gemini embeddings -> Pinecone
Ask      question -> embedding -> 5 closest chunks -> Gemini -> answer with citations
```

The app refuses to answer when no chunk is similar enough to the question, when Gemini finds no
answer in the chunks, or when the answer cites no source.

## Roadmap

| Phase | What gets built | Status |
|---|---|---|
| 1 | FastAPI skeleton, PDF upload + local storage; React app with Home and Upload pages | ✅ Done |
| 2 | PDF text extraction per page (PyMuPDF), chunking with page numbers; document list API + **Document List page** | ✅ Done |
| 3 | Gemini embeddings, storing chunks in **Pinecone** with metadata (document, page, chunk #) | ✅ Done |
| 4 | Question answering: retrieve top chunks → **relevance threshold** ("I could not find sufficient information…") → Gemini answer with **citations** | ✅ Done |
| 5 | **Chat page** with Answer panel and Sources panel (each document once, with the passages used) | ✅ Done |
| 6 | Polish: delete documents, loading and error states, chat history in the browser | ✅ Done |
| 7 | **Sign-in** with Google or GitHub (Firebase); every user has private documents and chats | ✅ Done |
| 8 | Word (.docx), text and Markdown files; **tables** keep their rows and columns | ✅ Done |
| 9 | **Pictures and scanned pages** read with Gemini; answers can show pictures, tables and charts; email sign-in; new design | ✅ Done |
| 10 | **Profiles** (name, date of birth, profession), a **People** page for the owner, a daily question limit per user | ✅ Done |
| 11 | **Ready to go online**: one app serves the website and the API; upload limits per user; 18+; privacy notice | ✅ Done |
| Later | Put it online | |

## Project structure

```
.
├── backend/
│   ├── app/
│   │   ├── main.py              # creates the FastAPI app, registers routes
│   │   ├── config.py            # settings (limits, chunk size, API keys from .env)
│   │   ├── auth.py              # checks who is signed in
│   │   ├── schemas.py           # API data shapes (documents, chunks, chat)
│   │   ├── routers/
│   │   │   ├── documents.py     # upload, list, get chunks, make searchable, delete
│   │   │   ├── chat.py          # ask a question
│   │   │   └── users.py         # your profile; the list of users for the owner
│   │   └── services/
│   │       ├── embeddings.py    # text -> vectors (Gemini)
│   │       ├── vector_store.py  # saves, searches and deletes vectors (Pinecone)
│   │       ├── answering.py     # question -> chunks -> Gemini -> cited answer
│   │       ├── document_processing.py # file -> text, tables and pictures -> chunks
│   │       ├── image_reading.py # pictures and scanned pages -> text (Gemini)
│   │       ├── storage.py       # saves and loads files, details and chunks
│   │       └── users.py         # profiles and question counts (SQLite)
│   ├── tests/
│   ├── uploads/                 # created automatically; stored files, details, chunks (git-ignored)
│   ├── users.db                 # created automatically; profiles (git-ignored)
│   ├── requirements.txt
│   ├── requirements-dev.txt
│   ├── pytest.ini
│   └── .env.example
└── frontend/
    ├── src/
    │   ├── main.tsx             # entry point, router setup
    │   ├── App.tsx              # page layout + routes
    │   ├── api.ts               # all calls to the backend
    │   ├── firebase.ts          # sign in and out (Google, GitHub, email)
    │   ├── history.ts           # keeps the chat in the browser (localStorage)
    │   ├── types.ts             # shared TypeScript types
    │   ├── utils.ts
    │   ├── components/
    │   │   ├── Sidebar.tsx      # the menu
    │   │   ├── AnswerPanel.tsx  # answer with clickable citations
    │   │   ├── SourcesPanel.tsx # documents and passages the answer used
    │   │   ├── BarChart.tsx     # draws a chart written by Gemini
    │   │   ├── DocumentImage.tsx # a picture from a document
    │   │   ├── FileIcon.tsx
    │   │   ├── DocumentCard.tsx # one document, with its chunks
    │   │   └── FileDropzone.tsx # drag-and-drop / click-to-choose box
    │   └── pages/
    │       ├── ChatPage.tsx
    │       ├── DocumentsPage.tsx
    │       ├── HomePage.tsx
    │       ├── LoginPage.tsx
    │       ├── PeoplePage.tsx   # everyone who uses the app (owner only)
    │       ├── ProfilePage.tsx  # shown once to new users, later under their name
    │       └── UploadPage.tsx
    ├── index.html
    ├── vite.config.ts           # proxies /api to the backend on port 8000
    ├── tsconfig.json
    └── package.json
```

**Rule of thumb:** `routers/` handle HTTP (request in, response out); `services/` do the actual work.

## Running it

You need **Python 3.11** and **Node.js 22 or newer** (LTS recommended).

**API keys** (once): copy `backend/.env.example` to `backend/.env` and fill in `GEMINI_API_KEY`
(from Google AI Studio) and `PINECONE_API_KEY` (from pinecone.io).

**Sign-in** (once): see [Setting up sign-in](#setting-up-sign-in).

**Backend** (terminal 1):
```powershell
cd backend
py -3.11 -m venv .venv
.venv\Scripts\activate
python -m pip install -r requirements-dev.txt
python -m uvicorn app.main:app --reload
```
API docs: http://localhost:8000/docs

**Frontend** (terminal 2):
```powershell
cd frontend
npm install
npm run dev
```
Open http://localhost:5173 and go to **Upload**.

**Tests** (in `backend/`): `python -m pytest`

> On this Windows machine, run Python tools with `python -m ...` (as above) rather than
> `pytest.exe` / `uvicorn.exe`: Smart App Control blocks the small `.exe` launchers that
> pip creates inside the venv.

## Setting up sign-in

1. In the [Firebase console](https://console.firebase.google.com), create a project (free plan).
2. Add a **Web app** to it. Firebase shows a config with an `apiKey` and a `projectId`.
3. Copy `frontend/.env.example` to `frontend/.env` and fill in both values.
4. Add `FIREBASE_PROJECT_ID=<your projectId>` to `backend/.env`.
5. In **Authentication**, under **Sign-in method**, turn on **Google** and **Email/Password**.
6. For **GitHub**: create an OAuth app in GitHub (Settings, Developer settings, OAuth Apps) with the
   callback URL `https://<your projectId>.firebaseapp.com/__/auth/handler`. Then turn on GitHub in
   Firebase and paste in the client ID and client secret.
7. In **Authentication**, under **Settings**, **Authorized domains**, make sure `localhost` is listed.
8. Add `OWNER_EMAIL=<your email>` to `backend/.env`. That account gets the **People** page.
9. Restart the backend and the frontend.

## How pictures work

1. On upload, PyMuPDF finds the pictures in a file. A page without text counts as a scan.
2. Gemini describes each picture, or copies out the text of a scanned page. The first 20 are read.
3. The description is embedded like any other text, with the number of the saved picture.
4. When an answer cites that description, the app shows the picture itself.

Charts and tables that Gemini creates use only numbers from the documents. A chart is a small text
block (`Name: 120`) that `BarChart.tsx` draws.

## How users are kept apart

1. The browser signs in with Firebase and gets a signed token that says who the user is.
2. Every request carries the token. `auth.py` checks its signature and reads the user ID.
3. The user ID picks the folder (`uploads/<user id>/`) and the Pinecone namespace
   (`user-<user id>`), so requests and searches never reach another user's documents.

The user ID always comes from the checked token, never from anything the browser claims.

## Who uses the app

- **Firebase console**, Authentication, Users: every account, with email and last sign-in.
- **People** page in the app: everyone who filled in a profile, with age, profession and activity.

Firebase keeps accounts and passwords; `users.db` keeps profiles and question counts. The backend
works out the age from the date of birth each time, so it is never out of date. The People page
needs a sign-in with `OWNER_EMAIL`, and the email must be verified (Google does this). Otherwise
anyone could create a password account with the owner's address.

Each user can ask `DAILY_QUESTION_LIMIT` questions a day (50 unless you change it in `.env`), so that one
person can't use up the free Gemini plan for everybody. For the same reason, a user can keep
`MAX_DOCUMENTS` documents (10) and upload `DAILY_UPLOAD_LIMIT` files a day (10).

## How the frontend talks to the backend

The React app calls relative URLs like `/api/documents/upload`. In development, Vite's proxy
(`vite.config.ts`) forwards anything under `/api` to FastAPI on port 8000. The browser sees a
single origin, so the backend needs no CORS configuration.

Online there is no Vite. `npm run build` turns the website into plain files in `frontend/dist`, and
FastAPI serves them next to the API (`main.py`), again from one address. To try it on your computer:

```powershell
cd frontend
npm run build
cd ../backend
python -m uvicorn app.main:app
```
Then open http://localhost:8000. Build again after each change to the frontend.

## Putting it online (Railway)

`railpack.json` tells Railway how to build the website, install the Python packages and start the app.

1. In [Railway](https://railway.com), create a project from this GitHub repository.
2. Add these variables to the service: `GEMINI_API_KEY`, `PINECONE_API_KEY`, `FIREBASE_PROJECT_ID`,
   `OWNER_EMAIL`, `VITE_FIREBASE_API_KEY`, `VITE_FIREBASE_PROJECT_ID`, and
   `UPLOAD_DIR=/data/uploads` and `USERS_DB=/data/users.db`.
3. Add a volume to the service with the mount path `/data`. Files stored there survive a restart.
4. Deploy, then generate a domain in the service's settings, under Networking.
5. Add that domain to the Authorized domains in Firebase.

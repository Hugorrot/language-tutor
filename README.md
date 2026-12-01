# Yapper: voice language tutor (AI Frontiers group project)

**Yapper** is a voice-based language tutor that remembers each learner's mistakes, turns them into flashcards
reviewed inside the app, and reuses them in the next conversation.

- **Backend:** Python + FastAPI (`backend/`)
- **Frontend:** HTML + JavaScript + CSS with React visual components, built with Vite (`frontend/`)
- **AI:** one OpenAI API key (GPT Luna for text, OpenAI speech-to-text, TTS and embeddings)
- **Memory:** SQLite for all data + a local vector DB (Chroma, `backend/data/chroma/`) so the tutor can
  find *similar* past mistakes and conversations, not only identical ones
- **Primary target language:** Italian (others work through settings)

The full project plan lives in the shared doc "AI Frontiers – Voice Language Tutor: Project Overview".

## Quick start

You need **Python 3.11+** and **Node.js 22+**. Run from the repository root:

```bash
# 1. Backend dependencies (once)
cd backend
python -m venv .venv
source .venv/bin/activate          # Windows Git Bash: source .venv/Scripts/activate
pip install -r requirements.txt
cp .env.example .env               # Windows: copy .env.example .env
cd ..

# 2. Frontend build (once, and again after every frontend change)
cd frontend
npm ci
npm run build
cd ..

# 3. Start
cd backend
uvicorn api:app --reload
```

Open <http://localhost:8000>.

- **No API key, or you don't want to spend money?** Put `FAKE_LLM=1` in `backend/.env`: everything works
  with canned answers (see [Offline mode](#offline-mode-no-api-key-no-cost)).
- **Free real chat, with browser voice where supported:** set `TEXT_ONLY=1`, `OPENROUTER_API_KEY=...`, and
  `LLM_MODEL=openrouter/free` in `backend/.env`. The conversation and extraction use a free
  OpenRouter model; embeddings are local approximations. The microphone uses the browser's
  speech recognition and tutor audio uses installed browser voices when available, without
  OpenRouter speech calls. Recognition support and language quality depend on the browser;
  some browsers process speech on a remote service. Typed messages always work.
  Data is isolated under `backend/data/text_only/`. Free model quotas are limited and
  `openrouter/free` can route to different models, so do not use this mode for final evaluation.
- **OpenRouter speech with the same key:** add `OPENROUTER_VOICE=1` to the above settings.
  Audio uses `openai/whisper-1` for transcription and `openai/gpt-4o-mini-tts-2025-12-15`
  for speech. These models are billed separately; free chat quotas do not cover speech.
  The default voice is `alloy`. You can override `OPENROUTER_ASR_MODEL`,
  `OPENROUTER_TTS_MODEL`, and `TTS_VOICE` with compatible models and voices.
  If the speech account has no balance, the app reports the HTTP 402 and can fall back to
  browser voice where supported. To avoid paid speech calls, use `OPENROUTER_VOICE=0`.
  Restart the backend and refresh the page after changing `.env`.

Unfinished conversations appear on Talk after a refresh. Resume or discard one before starting
a new session. If finishing fails because the provider is unavailable, use **Finish & save** again:
the backend reuses saved errors and cards and returns the same result after completion. Review
cards can be edited from the Review screen without resetting their scheduling history.
- **Real tutor:** put the shared key in `OPENAI_API_KEY` in `backend/.env` and remove `FAKE_LLM`.

### Natural tutor voice and switching providers

The current browser voice depends on installed system voices, so it may sound robotic. For a
natural voice while keeping free OpenRouter chat, create a free ElevenLabs account and set
`ELEVENLABS_API_KEY` and `ELEVENLABS_VOICE_ID` in `backend/.env`. The voice ID must be available
to your account; copy it from My Voices. With `TTS_PROVIDER=auto` (the default), tutor replies
use ElevenLabs Flash v2.5. Microphone input continues to use the browser's speech recognition,
which varies by browser. ElevenLabs free credits are limited; if speech generation fails,
the tutor message remains visible and the browser voice can play it. You can also set
`TTS_PROVIDER=browser` for the fully free local voice option.

When your group switches to OpenAI, set `AI_PROVIDER=openai`, `OPENAI_API_KEY=sk-...`, and
`OPENAI_LLM_MODEL=gpt-4o-mini`. Leave `TTS_PROVIDER=auto` and set `TTS_VOICE=marin` for the
OpenAI speech voice. `AI_PROVIDER=openai` overrides the older `TEXT_ONLY=1` setting and
ignores an old `LLM_MODEL=openrouter/free`; it routes chat, transcription, speech, and embeddings
to OpenAI. Restart the backend and refresh the browser after editing `.env`. The app uses a
separate database for the OpenRouter text mode, so existing practice data will not appear
in OpenAI mode. The configured OpenAI transcription and speech models require API billing.

On the first **Home** page, open **Advanced settings → API settings**. Select OpenAI or
OpenRouter and paste your own API key, or browse a local `.env` file to fill the form, then
click **Use this key**. The file is read in your browser: it is not uploaded. Your selected
key is kept in this tab's session storage and passed in request headers to the backend; it
is cleared when the tab session ends or you click **Clear key**. Use HTTPS and only a deployment
you trust: the backend receives your key to call the provider. No server restart is needed.
OpenAI keys use OpenAI chat, transcription and speech; OpenRouter keys use OpenRouter chat
and browser speech where supported. Existing local `.env` configuration remains a fallback
when no personal key is selected. Keep `.env` files private and out of Git.

**Account approval:** With Supabase Auth enabled, run `backend/data/premium_schema.sql` in the
Supabase SQL Editor. An administrator can then approve an existing registered account with:

```sql
INSERT INTO public.premium_memberships (user_id, status)
SELECT id, 'active' FROM auth.users WHERE lower(email) = lower('your-email@example.com')
ON CONFLICT (user_id) DO UPDATE SET status = 'active', expires_at = NULL, approved_at = now();
```

Check that the query inserted or updated a row before setting `APPROVAL_REQUIRED=1` in
`backend/.env` and restarting the server. An unapproved or expired account can sign in,
but cannot use the tutor, review, progress, or any private API. To revoke access, set
`status = 'revoked'` for that user's ID in Supabase SQL Editor. This is manual access
control; it does not process payments or subscriptions.

**Admin page:** Run `backend/data/admin_schema.sql` in the Supabase SQL Editor. Verify
the intended administrator in Authentication > Users, then add that exact Auth UUID:

```sql
INSERT INTO public.platform_admins (user_id) VALUES ('ADMIN_AUTH_UUID')
ON CONFLICT (user_id) DO NOTHING;
```

Set `ADMIN_ENABLED=1` in `backend/.env` and restart the backend. The admin can open
**Advanced settings → Manage accounts** on Home to approve or deny users. This page
lists the registered email addresses for account management; only an administrator
can call its API. Admin privileges themselves are managed only in SQL Editor.

**Hosting note:** Supabase Postgres stores learner records and vectors when `DATABASE_URL`
is set. The Vercel build places frontend assets in `public/`; FastAPI serves the API.
On Vercel the speech cache is bypassed and the optional usage file may be unavailable.
The local `.env` import endpoint is disabled there. Keep deployment secrets private.

To test new features without a key, use `FAKE_LLM=1`: choose **Find my level** on the Talk
screen, answer four questions, and check Profile; then start a normal session, make a mistake,
end it, and review the resulting card. Real speech streaming and latency require a real voice
provider. With the backend running, `python eval/compare_streaming.py` compares three identical
text turns with whole-reply and sentence-by-sentence audio; it makes paid calls.
- **Black, empty page?** The frontend is not built: step 2 creates `frontend/generated/`, which is not in git.

The sections below explain each step in more detail.

## Setup (once)

```bash
git clone <repo-url>
cd language-tutor/backend
python -m venv .venv
source .venv/bin/activate        # Windows Git Bash: source .venv/Scripts/activate
pip install -r requirements.txt
cp .env.example .env             # then paste the shared OpenAI key into .env
```

**Never commit `.env`.** It is already in `.gitignore`.

The full local/offline dependencies live in `backend/requirements.txt`. The root
`requirements.txt` contains the slimmer hosted dependencies for Vercel, without the
local Chroma database. React dependencies use the committed npm lockfile.

## Deploy on Vercel

Deploy the repository root as a FastAPI project from the integrated branch. The build
command in `vercel.json` installs and builds the frontend and copies its static files
to `public/`. The Python entry point is `app.py`.

Before deploying, run `backend/data/orfeo_migration.sql` in the Supabase SQL Editor.
Existing projects also need `auth_schema.sql`, `premium_schema.sql` and `admin_schema.sql`
from earlier setup. Do not rerun the initial `postgres_schema.sql` to migrate a live DB.

In Vercel Project Settings → Environment Variables, set `DATABASE_URL` (Supabase
transaction pooler URI), `SUPABASE_URL`, `SUPABASE_PUBLISHABLE_KEY`, `AUTH_ENABLED=1`,
`APPROVAL_REQUIRED=1`, and `ADMIN_ENABLED=1`. Set `AI_PROVIDER=openai` for the intended
OpenAI provider; learners add their own OpenAI API keys in Advanced settings. Do not put
the database password or provider secrets in frontend variables or Git.

After Vercel gives you a deployment URL, add its exact origin to Supabase Authentication
→ URL Configuration → Redirect URLs. Set Site URL to the production origin when ready.
Preview domains need their own redirect URL entries. Test sign-in, an unapproved account,
the admin approval page, a typed conversation, Review, Progress and voice in a preview
before promoting it. A deploy is not verified by the local build alone.

## Run

Build the frontend once before starting FastAPI (requires Node.js 22+):

```bash
cd frontend
npm ci
npm run build
cd ..
```

The build writes `frontend/generated/app.js` and `app.css`, which the existing FastAPI static mount serves. Rebuild after frontend changes when using port 8000. Generated files and `doc/` are git-ignored.


```bash
cd backend
uvicorn api:app --reload
```

Then open <http://localhost:8000> in the browser. The backend also serves the frontend.

Interactive API docs (try every endpoint by hand): <http://localhost:8000/docs>

### Frontend development and design preview

```bash
cd frontend
npm ci
npm run dev
```

Open <http://localhost:5173>. Vite provides hot reload and proxies `/api` to FastAPI on port 8000.

For an explicitly labeled preview using sample data, open <http://localhost:5173/?preview=1>.
Preview onboarding uses session storage, separately from the real learner profile. Sample responses
have no real tutor audio or persistence; the complete voice loop requires the backend and its API key.
On a phone, the preview can be opened through the dev server's network URL. Real microphone input
on a phone requires HTTPS (localhost is the browser's local development exception).

React Bits visual components live in `frontend/src/components/`; provenance and integration notes are in its README.
`src/main.jsx` mounts the subdued cursor, SplitText headings, CurvedLoop, and staged page reveals.
`src/Navigation.jsx` provides the bottom Dock, which shrinks when idle and expands on hover, keyboard focus, or touch. `src/enhancements.jsx` applies Magnet,
SpotlightCard, CountUp, and one StarBorder primary action per view. `src/orbBridge.jsx` connects the Orb
to conversation state and audio levels. Cursor effects are limited to fine pointers with no reduced-motion preference.
The API contract is `API.md`: it changed once (level up: `level_suggestion` in `/session/end`, `level` in
`PATCH /api/learner`), and the frontend follows it.

VoicePill, WakeSlider, SquishSwitch, StatusMark, SwipeRow, and SwipeToast provide the functional
voice, preference, status, and feedback controls. Audio preferences are available under
"Make yourself comfortable" during an active conversation. Language and topic choices live
under "Settings" before a session. Run `npm test` from `frontend/`
for the microphone resource-cleanup and playback-rate tests.

### Selection and visual controls

GlideSelect provides the language and topic options, including onboarding and language
filters. Scanner provides the subtle teal/sage/peach background. The Dock uses larger,
always-readable labels inside its tiles, and VoicePill reserves its full capsule width so
its expansion stays centered. Builds version their generated script and stylesheet links
by content hash to avoid stale browser assets.


## Who owns what

| Role | Folders |
| --- | --- |
| Voice pipeline | `backend/voice/`, `frontend/js/audio.js` |
| Tutor & planner | `backend/tutor/`, `backend/prompts/tutor_system.md` |
| Errors & cards | `backend/analysis/`, `backend/cards/generator.py`, error + card prompts |
| Memory (vector DB) | `backend/memory/` |
| Frontend, review & integration | `frontend/`, `backend/api.py`, `backend/cards/scheduler.py`, `backend/data/` |
| Evaluation & report | `eval/`, `report/` |

## Memory (vector DB)

`backend/memory/` adds long-term memory on top of SQLite:

- **Concepts** (`concepts.py`): every new mistake is compared with the learner's past mistakes. If it is
  similar enough (`CONCEPT_SIMILARITY_LOW`/`_HIGH` in `config.py`; in between an LLM decides) it joins the same concept, so "Possessives take an
  article" and "Use the article before possessive adjectives" count as one recurring mistake. Used by the
  Progress tab, the planner, card de-duplication and "fixed" detection.
- **Retrieval** (`retrieval.py`): what the learner said and the session summaries are embedded at the end
  of each session. The tutor gets the most related memories at session start (by scenario) and at each
  turn (by the learner's latest message).
- **Search** (`GET /api/memory/search`, Progress tab): "how many times did I say X?"

`MEMORY_MODE` (`vector`, `sql` or `none`) switches memory off for the evaluation baselines. If you delete
`backend/data/tutor.db`, also delete `backend/data/chroma/` so the two stay in sync.

## Level up

The level is stored per language and every learner starts at A2. At the end of a session
`analysis/placement.py` may **suggest** one level up: only if, since the level was last set, the learner
finished ≥ 3 sessions, answered ≥ 5 cards with ≥ 75% Good/Easy (`LEVEL_UP_*` in `config.py`), and the LLM's
estimate of the last 3 sessions is higher. The app asks the learner, who accepts or declines; the level can
also be changed by hand in the Profile. See `level_suggestion` in `API.md`.

## Offline mode (no API key, no cost)

Set `FAKE_LLM=1` in `backend/.env` (or in the shell) and start the backend as usual. Every call in
`backend/tutor/llm.py` then goes to `backend/tutor/fake_llm.py` instead of OpenAI:

- **Tutor and summary:** canned Italian replies marked `[offline]`; the tutor recasts the learner's mistakes.
- **Errors and cards:** a few common Italian mistakes (missing article with possessives, *avere* instead of
  *essere*, *sono 22 anni*, *mi piace* + plural, *la problema*, missing accents) are found with regular
  expressions, and cloze/reverse cards are built from them.
- **Speech to text:** returns sample learner sentences with mistakes, one per turn. **Text to speech:** no audio.
- **Embeddings:** deterministic bag of words, so concept grouping and memory search still work.

It tests the plumbing (endpoints, database, vector DB, FSRS, frontend), not the quality of the tutor.
Offline data goes to `backend/data/fake/`, separate from the real `tutor.db` and `chroma/`; delete that
folder to start over. Other target languages work, but no mistakes are found in them.

## Team rules

1. The contracts are `API.md` (endpoints) and `backend/schemas.py` (error and card format).
   Change them only after telling the group.
2. All OpenAI calls go through `backend/tutor/llm.py`. No other file imports `openai`.
3. Work on a branch, open a pull request, merge to `main` every evening.
4. Feature freeze on day 8.

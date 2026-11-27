# EduScribe

EduScribe is a comprehensive application for processing live lecture recordings. It records audio, transcribes it in real-time, extracts key concepts, calculates an "importance score" based on speech tone and keywords, and generates structured, highly detailed academic notes using AI.

## Project Structure

- **`/backend`**: A Python-based REST API built with FastAPI. It handles audio processing (Whisper), importance scoring, database interactions (Supabase), and communicates with LLMs (Groq, Anthropic, Gemini) for generating notes.
- **`/frontend`**: A Next.js application (React) styled with Tailwind CSS, providing the user interface for recording lectures and viewing notes.

---

## Prerequisites

Before running this project locally, ensure you have the following installed on your machine:

1. **Python 3.9+**
2. **Node.js (v18+) and npm**
3. **FFmpeg**: Required for audio processing (`pydub` needs it to convert audio files). 
   - **Windows**: Download from [gyan.dev](https://www.gyan.dev/ffmpeg/builds/) or install via winget (`winget install ffmpeg`).
   - **Mac**: `brew install ffmpeg`
   - **Linux**: `sudo apt install ffmpeg`

---

## 🚀 Getting Started

### 1. Clone the Repository

```bash
git clone https://github.com/your-username/eduscribe.git
cd eduscribe
```

### 2. Backend Setup

Open a terminal and navigate to the `backend` directory:

```bash
cd backend
```

**Step 2.1: Create and activate a Virtual Environment**
```bash
# Create virtual environment
python -m venv venv

# Activate (Windows)
venv\Scripts\activate
# Activate (Mac/Linux)
source venv/bin/activate
```

**Step 2.2: Install Dependencies**
```bash
pip install -r requirements.txt
```

**Step 2.3: Environment Variables**
Create a `.env` file in the `backend` directory with the following variables:
```env
SUPABASE_URL=your_supabase_project_url
SUPABASE_KEY=your_supabase_anon_key

# Add at least one of these LLM keys for the notes generation feature
GROQ_API_KEY=your_groq_key
GEMINI_API_KEY=your_gemini_key
ANTHROPIC_API_KEY=your_anthropic_key
```

**Step 2.4: Create the database tables**
In the Supabase dashboard open **SQL Editor → New query**, paste the contents of [`backend/schema.sql`](backend/schema.sql) and run it. This creates the `subjects` and `lectures` tables the backend expects, enables the `vector` (pgvector) extension, and creates the `lecture_chunks` table and `match_lecture_chunks` function used for retrieval. The script is safe to run again on an existing database.

> **Retrieval (RAG):** when a lecture is created with slides or a PYQ paper, each slide and each question is embedded with `all-MiniLM-L6-v2` and stored in `lecture_chunks`. Notes generation then puts only the slides and questions that best match the lecture's chunk summaries into the prompt. Lectures created before this table existed fall back to the first 1,500 characters of slide text and 1,000 characters of PYQ text.

> Without a valid Supabase config the server still starts, but the subject/lecture endpoints return a `503` with a message explaining what is missing. Open `http://localhost:8000/` to check: it reports `"database_configured": true/false`.

**Step 2.5: Run the Backend Server**
```bash
uvicorn main:app --reload
```
The backend API will be available at `http://localhost:8000`.

---

### 3. Frontend Setup

Open a *new* terminal window and navigate to the `frontend` directory:

```bash
cd frontend
```

**Step 3.1: Install Dependencies**
```bash
npm install
```

**Step 3.2: Environment Variables**
Create a `.env.local` file in the `frontend` directory:
```env
NEXT_PUBLIC_API_URL=http://localhost:8000
```

**Step 3.3: Run the Development Server**
```bash
npm run dev
```
The frontend application will be available at `http://localhost:3000`.

---

## Usage

1. Start both the backend and frontend servers.
2. Open your browser and navigate to `http://localhost:3000`.
3. Create a Subject and add a Lecture. You can upload contextual documents (PPTX or PDF) to improve note accuracy.
4. Hit the "Record" button to start processing your live lecture!

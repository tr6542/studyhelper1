# studyhelper1

Simple application that helps you with learning how to explain topics and ideas from uploaded notes/lectures. More features likely to come.

1. Add your notes: PDFs, photos, Word or text files, a Google Docs link, or pasted text.
2. Claude writes practice questions from them.
3. Explain each answer in your own words, and Claude tells you what to improve.

[WALKTHROUGH.md](WALKTHROUGH.md) explains how the code works, step by step.

## Set up (Windows, Python 3.10 or newer)

```powershell
py -3 -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
copy .env.example .env
```

Create an API key at https://platform.claude.com/keys/api-keys and put it in `.env`. API use is billed to your Claude Console account.

## Run

```powershell
.venv\Scripts\python app.py
```

Then open http://127.0.0.1:5000. Press Ctrl+C in the terminal to stop.

## Test

The tests use a stand-in for Claude, so they need no key and cost nothing.

```powershell
.venv\Scripts\python -m pytest
```

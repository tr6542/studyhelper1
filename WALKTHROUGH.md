# How the study helper works

```
Browser                    Your server                         Claude API
index.html, script.js      app.py -> notes.py -> tutor.py

  notes            ----->  convert to content blocks   ----->  writes questions
  questions        <-----  save the notes and questions <----

  your explanation ----->  saved notes + question +     ----->  compares them
                           your explanation
  feedback         <-----                              <-----
```

The browser never talks to Claude directly. Anyone can read a web page's code, so an API key there could be stolen. The key stays on the server.

## Step 1: Turn notes into content blocks (`notes.py`)

A message to Claude can contain a list of *content blocks*. A photo looks like this:

```python
{"type": "image", "source": {"type": "base64", "media_type": "image/jpeg", "data": "..."}}
```

API requests are JSON, which can only hold text. Base64 is a way to write a file's bytes as text.

| You add | Claude gets | Why |
|---|---|---|
| PDF | `document` block | Claude reads both the text and the pictures on each page |
| Photo | `image` block | Turned upright and shrunk first, so it's quicker and cheaper to send |
| Word, TXT, MD, pasted text | `text` block | Only the words are needed (pictures in Word files are skipped) |
| Google Docs link | `document` block | The server downloads the doc as a PDF |

`build_note_blocks()` is the starting point. It converts each source and returns one list.

## Step 2: Ask for questions (`make_questions` in `tutor.py`)

The message is the note blocks followed by a request. Notes go first because Claude does better with long material before the instructions.

Plain text would be hard for the page to split into questions, so the app uses *structured outputs*. You describe the shape you want as a class:

```python
class Question(BaseModel):
    topic: str
    question: str
```

Pass a class as `output_format`, and `response.parsed_output` is a Python object with those fields.

## Step 3: Ask for feedback (`give_feedback` in `tutor.py`)

This works the same way, with a different request and a bigger class, `Feedback`. Its fields become the sections you see on the page.

Two ideas matter here:

- **The API has no memory.** Claude doesn't remember writing the questions. `app.py` keeps your notes in `study_sets` and sends them again with every answer.
- **Prompt caching** makes that cheaper. `cache_control` marks the end of the notes, so for the next hour Claude can reuse them instead of reading them again at full price. Very short notes are below the minimum size and aren't cached.

## Step 4: The API call (`ask_claude` in `tutor.py`)

Both requests go through this one function:

| Setting | What it does |
|---|---|
| `model` | Which Claude model answers |
| `max_tokens` | The most Claude may write, including its thinking. A token is about three quarters of a word |
| `system` | Claude's role and standing rules |
| `messages` | The conversation. Here it's always one user message |
| `output_format` | The class the reply must match |
| `output_config` | `effort` sets how hard Claude thinks |
| `betas`, `fallbacks` | If a safety filter declines harmless notes, another Claude model tries |

The `except` lines turn technical errors, such as a bad key or no internet, into messages a student can act on. A request can also succeed without a usable answer, so the code checks `stop_reason`. `end_turn` means Claude finished normally.

## Step 5: The web server (`app.py`)

Flask connects web addresses to Python functions:

| Address | What it does |
|---|---|
| `GET /` | Sends the page |
| `POST /api/questions` | Takes notes, returns questions and a `study_id` |
| `POST /api/feedback` | Takes a `study_id`, a question number and an answer, returns feedback |

The `study_id` is how the server finds the right saved notes. They're only in memory, so restarting the server clears them.

## Step 6: The page (`templates/` and `static/`)

`index.html` holds the structure, `style.css` the look, and `script.js` the behaviour. `script.js` sends forms with `fetch()` and builds the results on the page without reloading it.

It adds text with `textContent`, never `innerHTML`. That way, HTML hidden in someone's notes shows up as plain characters instead of running.

## Things to try

1. In `tutor.py`, change `SYSTEM_PROMPT` so the tutor only gives hints, and compare the feedback.
2. Add a `difficulty` field to `Question`, then show it in `script.js`.
3. Print `response.usage` in `ask_claude` to see how many tokens each request uses. Submit two answers and watch `cache_read_input_tokens`.
4. Save `study_sets` to a file so your sessions survive a restart.

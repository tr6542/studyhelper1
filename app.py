"""The web server: connects the page in your browser to notes.py and tutor.py."""

import uuid

from dotenv import load_dotenv
from flask import Flask, jsonify, render_template, request

from notes import NotesError, build_note_blocks
from tutor import TutorError, give_feedback, make_questions

load_dotenv()  # reads .env, so the anthropic library can find your API key

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 60 * 1024 * 1024  # biggest upload we accept

# Notes and questions for each study session, kept in memory. The Claude API
# remembers nothing between requests, so we keep the notes and send them each time.
# Restarting the server clears this.
study_sets = {}


@app.get("/")
def home():
    return render_template("index.html")


@app.post("/api/questions")
def create_questions():
    files = [(f.filename, f.read()) for f in request.files.getlist("files") if f.filename]
    note_blocks = build_note_blocks(
        files,
        pasted_text=request.form.get("text", ""),
        doc_link=request.form.get("doc_link", ""),
    )
    count = min(max(request.form.get("count", 5, type=int), 1), 10)
    questions = make_questions(note_blocks, count)

    study_id = uuid.uuid4().hex
    study_sets[study_id] = {"note_blocks": note_blocks, "questions": questions}
    return jsonify(study_id=study_id, questions=[q.model_dump() for q in questions])


@app.post("/api/feedback")
def create_feedback():
    body = request.get_json()
    study_set = study_sets.get(body.get("study_id"))
    if study_set is None:
        return jsonify(error="This study session has ended. Create your questions again."), 404

    answer = body.get("answer", "").strip()
    if not answer:
        return jsonify(error="Write an explanation first."), 400

    question = study_set["questions"][body["question_index"]]
    feedback = give_feedback(study_set["note_blocks"], question.question, answer)
    return jsonify(feedback.model_dump())


# Flask runs these whenever one of our own errors is raised, so the functions
# above don't need their own try/except.


@app.errorhandler(NotesError)
def notes_problem(error):
    return jsonify(error=str(error)), 400


@app.errorhandler(TutorError)
def tutor_problem(error):
    return jsonify(error=str(error)), 502


@app.errorhandler(413)
def upload_too_big(error):
    return jsonify(error="That upload is too big. Try fewer or smaller files."), 413


if __name__ == "__main__":
    app.run(port=5000)

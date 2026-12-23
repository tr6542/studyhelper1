"""Tests for the web routes. Claude is replaced with a stand-in, so these are free to run."""

import pytest

import app as web
from tutor import Feedback, Question, TutorError


@pytest.fixture
def client():
    web.study_sets.clear()
    return web.app.test_client()


@pytest.fixture
def study_id(client, monkeypatch):
    monkeypatch.setattr(web, "make_questions", lambda blocks, count: [Question(topic="Cells", question="Explain cells.")])
    return client.post("/api/questions", data={"text": "cell notes"}).get_json()["study_id"]


def test_feedback_uses_the_saved_notes_and_question(client, study_id, monkeypatch):
    seen = {}

    def fake_feedback(blocks, question, answer):
        seen.update(blocks=blocks, question=question, answer=answer)
        return Feedback(rating="Strong", summary="Good", strengths=[], corrections=[],
                        missing_points=[], next_steps=[], example_answer="")

    monkeypatch.setattr(web, "give_feedback", fake_feedback)
    reply = client.post("/api/feedback", json={"study_id": study_id, "question_index": 0, "answer": " mine "})
    assert reply.get_json()["rating"] == "Strong"
    assert "cell notes" in seen["blocks"][0]["text"]
    assert (seen["question"], seen["answer"]) == ("Explain cells.", "mine")


def test_empty_answer_is_rejected(client, study_id):
    reply = client.post("/api/feedback", json={"study_id": study_id, "question_index": 0, "answer": " "})
    assert reply.status_code == 400


def test_unknown_session_is_explained(client):
    reply = client.post("/api/feedback", json={"study_id": "old", "question_index": 0, "answer": "a"})
    assert reply.status_code == 404 and "again" in reply.get_json()["error"]


def test_problems_reach_the_page_as_messages(client, monkeypatch):
    assert client.post("/api/questions", data={}).status_code == 400

    def fail(blocks, count):
        raise TutorError("Claude is busy")
    monkeypatch.setattr(web, "make_questions", fail)
    reply = client.post("/api/questions", data={"text": "x"})
    assert (reply.status_code, reply.get_json()["error"]) == (502, "Claude is busy")

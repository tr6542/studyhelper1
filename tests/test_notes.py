import base64
import io
from types import SimpleNamespace

import docx
import pytest
from PIL import Image

import notes
from notes import NotesError, build_note_blocks


def png(size=(50, 40), color=(255, 0, 0, 255)):
    output = io.BytesIO()
    Image.new("RGBA", size, color).save(output, format="PNG")
    return output.getvalue()


def decode_image(block):
    return Image.open(io.BytesIO(base64.b64decode(block["source"]["data"])))


def test_sources_are_combined_with_files_first():
    blocks = build_note_blocks([("a.pdf", b"%PDF-1.4 x"), ("b.png", png())], pasted_text="hello")
    assert [block["type"] for block in blocks] == ["document", "image", "text"]
    assert "hello" in blocks[2]["text"]


def test_big_photo_is_shrunk_and_becomes_jpeg():
    image = decode_image(build_note_blocks([("photo.PNG", png((4000, 1000)))])[0])
    assert image.format == "JPEG"
    assert image.size == (2000, 500)


def test_transparent_image_gets_a_white_background():
    image = decode_image(build_note_blocks([("a.png", png(color=(0, 0, 0, 0)))])[0])
    assert image.getpixel((5, 5)) == (255, 255, 255)


def test_sideways_phone_photo_is_turned_upright():
    output = io.BytesIO()
    exif = Image.Exif()
    exif[0x0112] = 6  # "rotate me 90 degrees"
    Image.new("RGB", (60, 20)).save(output, format="JPEG", exif=exif)
    assert decode_image(build_note_blocks([("p.jpg", output.getvalue())])[0]).size == (20, 60)


def test_word_document_includes_tables():
    document = docx.Document()
    document.add_paragraph("Glycolysis happens in the cytoplasm.")
    table = document.add_table(rows=1, cols=2)
    table.cell(0, 0).text, table.cell(0, 1).text = "ATP", "2"
    output = io.BytesIO()
    document.save(output)
    text = build_note_blocks([("n.docx", output.getvalue())])[0]["text"]
    assert "cytoplasm" in text and "ATP | 2" in text


@pytest.mark.parametrize("name, data", [
    ("a.exe", b"x"), ("a.pdf", b"not a pdf"), ("a.png", b"nope"), ("a.docx", b"nope"), ("a.txt", b"  "),
])
def test_bad_files_are_rejected(name, data):
    with pytest.raises(NotesError):
        build_note_blocks([(name, data)])


def test_no_notes_is_rejected():
    with pytest.raises(NotesError):
        build_note_blocks([], pasted_text="   ")


def test_google_doc_is_downloaded_as_pdf(monkeypatch):
    seen = []
    def fake_get(url, **kwargs):
        seen.append(url)
        return SimpleNamespace(ok=True, content=b"%PDF-1.4")
    monkeypatch.setattr(notes.requests, "get", fake_get)
    blocks = build_note_blocks([], doc_link="https://docs.google.com/document/d/abc_-1/edit?tab=t.0")
    assert blocks[0]["type"] == "document"
    assert seen == ["https://docs.google.com/document/d/abc_-1/export"]


def test_private_google_doc_is_explained(monkeypatch):
    monkeypatch.setattr(notes.requests, "get", lambda *a, **k: SimpleNamespace(ok=True, content=b"<html>"))
    with pytest.raises(NotesError, match="Anyone with the link"):
        build_note_blocks([], doc_link="https://docs.google.com/document/d/abc/edit")


@pytest.mark.parametrize("link", ["http://localhost:5000/", "https://docs.google.com.evil.com/document/d/a"])
def test_other_links_are_never_fetched(monkeypatch, link):
    monkeypatch.setattr(notes.requests, "get", lambda *a, **k: pytest.fail("should not fetch"))
    with pytest.raises(NotesError):
        build_note_blocks([], doc_link=link)

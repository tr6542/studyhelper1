"""Step 1: turn whatever the student gives us into "content blocks".

A message to Claude can hold a list of content blocks, and each block is a small
dictionary: a text block, an image block, or a document (PDF) block. This file
converts every kind of notes into those three. It never talks to Claude.
"""

import base64
import io
import re

import docx
import requests
from PIL import Image, ImageOps

# Claude accepts requests up to 32 MB. We stop earlier to leave some room.
MAX_NOTES_BYTES = 28 * 1024 * 1024

# Longest side of an image, in pixels. Handwriting stays readable at this size.
MAX_IMAGE_SIDE = 2000

IMAGE_EXTENSIONS = {"png", "jpg", "jpeg", "webp", "gif"}
TEXT_EXTENSIONS = {"txt", "md"}


class NotesError(Exception):
    """A problem with the notes, worded so we can show it to the student."""


def build_note_blocks(files, pasted_text="", doc_link=""):
    """Combine every source of notes into one list of content blocks.

    files is a list of (filename, bytes) pairs.
    """
    blocks = [file_to_block(name, data) for name, data in files]

    if doc_link.strip():
        blocks.append(google_doc_to_block(doc_link))
    if pasted_text.strip():
        blocks.append(text_block(pasted_text))

    if not blocks:
        raise NotesError("Add some notes first: a file, a Google Docs link, or pasted text.")
    if sum(block_size(block) for block in blocks) > MAX_NOTES_BYTES:
        raise NotesError("Those notes are too big to send at once. Try fewer or smaller files.")
    return blocks


def file_to_block(name, data):
    """Pick the right converter by looking at the file extension."""
    extension = name.rsplit(".", 1)[-1].lower()

    if extension == "pdf":
        return pdf_block(data, name)
    if extension in IMAGE_EXTENSIONS:
        return image_block(data, name)
    if extension == "docx":
        return text_block(read_docx(data, name))
    if extension in TEXT_EXTENSIONS:
        return text_block(data.decode("utf-8", errors="replace"))
    raise NotesError(f"{name} isn't a supported file. Use PDF, PNG, JPG, WEBP, GIF, DOCX, TXT or MD.")


def text_block(text):
    if not text.strip():
        raise NotesError("One of your notes has no text in it.")
    return {"type": "text", "text": f"<notes>\n{text}\n</notes>"}


def pdf_block(data, name):
    if not data.startswith(b"%PDF"):
        raise NotesError(f"{name} doesn't look like a real PDF.")
    return {
        "type": "document",
        "source": {"type": "base64", "media_type": "application/pdf", "data": to_base64(data)},
    }


def image_block(data, name):
    """Turn a photo the right way up, shrink it if it's huge, and save it as a JPEG."""
    try:
        image = Image.open(io.BytesIO(data))
        image = ImageOps.exif_transpose(image)  # phones store rotation separately
        image.thumbnail((MAX_IMAGE_SIDE, MAX_IMAGE_SIDE))  # only ever shrinks

        # JPEG has no transparency, so put see-through images on a white page.
        image = image.convert("RGBA")
        page = Image.new("RGB", image.size, "white")
        page.paste(image, mask=image.getchannel("A"))
    except (OSError, Image.DecompressionBombError) as error:
        raise NotesError(f"{name} couldn't be opened as an image.") from error

    output = io.BytesIO()
    page.save(output, format="JPEG", quality=88)
    return {
        "type": "image",
        "source": {"type": "base64", "media_type": "image/jpeg", "data": to_base64(output.getvalue())},
    }


def read_docx(data, name):
    """Get the text out of a Word file, including text inside tables."""
    try:
        document = docx.Document(io.BytesIO(data))
    except Exception as error:  # python-docx raises many different types for bad files
        raise NotesError(f"{name} couldn't be opened as a Word document.") from error

    lines = []
    for item in document.iter_inner_content():  # paragraphs and tables, in order
        if hasattr(item, "rows"):
            lines += [" | ".join(cell.text for cell in row.cells) for row in item.rows]
        else:
            lines.append(item.text)
    return "\n".join(lines)


def google_doc_to_block(link):
    """Download a Google Doc as a PDF. It must be shared with anyone who has the link."""
    match = re.match(r"https://docs\.google\.com/document/(?:u/\d+/)?d/([\w-]+)", link.strip())
    if not match:
        raise NotesError("That isn't a Google Docs link. It should start with https://docs.google.com/document/d/")

    # We build the address ourselves from the document's ID, so the app can only
    # ever download Google Docs and not any address someone types in.
    url = f"https://docs.google.com/document/d/{match.group(1)}/export"
    try:
        response = requests.get(url, params={"format": "pdf"}, timeout=30)
    except requests.RequestException as error:
        raise NotesError("Couldn't reach Google Docs. Check your internet connection.") from error

    # For a private doc, Google sends back a sign-in page instead of a PDF.
    if not response.ok or not response.content.startswith(b"%PDF"):
        raise NotesError(
            "Couldn't open that Google Doc. In Google Docs choose Share, then set "
            "General access to 'Anyone with the link'."
        )
    return pdf_block(response.content, "Google Doc")


def to_base64(data):
    """Write binary data as plain text, because JSON can only carry text."""
    return base64.standard_b64encode(data).decode("ascii")


def block_size(block):
    return len(block["text"].encode()) if block["type"] == "text" else len(block["source"]["data"])

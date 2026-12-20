"""Tests de la extracción de adjuntos (app/attachments.py).

Generan los PDF y Word en memoria (tests/files.py): no hay archivos de
prueba en disco ni llamadas a ninguna API.
"""

import pytest

from app.attachments import (
    UnreadableAttachmentError,
    UnsupportedAttachmentError,
    build_transcript,
    extract_text,
)
from tests.files import make_docx, make_pdf


def test_extracts_text_from_pdf():
    """Del PDF sale el texto de la página."""
    pdf = make_pdf("El equipo sera de 8 personas.")

    assert "El equipo sera de 8 personas." in extract_text("spec.pdf", pdf)


def test_extracts_paragraphs_and_tables_from_docx():
    """Del Word salen los párrafos y, después, la tabla fila a fila."""
    docx = make_docx(
        ["Especificación de PadelGo."],
        table=[["Fase", "Semanas"], ["Diseño", "2"]],
    )

    text = extract_text("spec.docx", docx)

    assert text == "Especificación de PadelGo.\nFase | Semanas\nDiseño | 2"


def test_extension_is_case_insensitive():
    """SPEC.PDF también se admite."""
    assert extract_text("SPEC.PDF", make_pdf("Hola")) == "Hola"


@pytest.mark.parametrize("filename", ["notas.txt", "plano.png", "antiguo.doc"])
def test_unsupported_type_raises(filename):
    """Lo que no es .pdf ni .docx se rechaza (el router responde 415)."""
    with pytest.raises(UnsupportedAttachmentError, match=filename):
        extract_text(filename, b"lo que sea")


def test_corrupt_file_raises_unreadable():
    """Un "PDF" que no es un PDF no se puede leer (el router responde 422)."""
    with pytest.raises(UnreadableAttachmentError, match="dañado"):
        extract_text("roto.pdf", b"esto no es un PDF")


def test_file_without_text_raises_unreadable():
    """Un Word sin texto (como un PDF escaneado) tampoco sirve."""
    with pytest.raises(UnreadableAttachmentError, match="no tiene texto"):
        extract_text("vacio.docx", make_docx([]))


def test_build_transcript_appends_each_attachment_with_its_separator():
    """Cada adjunto va detrás de la transcripción, con su separador."""
    transcript = build_transcript(
        "Queremos una app de pádel.",
        [("spec.pdf", "Equipo de 8."), ("precios.docx", "Fase | Coste")],
    )

    assert transcript == (
        "Queremos una app de pádel.\n\n"
        "--- attachment: spec.pdf ---\nEquipo de 8.\n\n"
        "--- attachment: precios.docx ---\nFase | Coste"
    )


def test_build_transcript_without_attachments_is_unchanged():
    """Sin adjuntos, la transcripción no cambia."""
    assert build_transcript("Solo texto.", []) == "Solo texto."

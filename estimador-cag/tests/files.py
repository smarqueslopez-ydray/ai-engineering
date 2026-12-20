"""Generadores de archivos PDF y Word para los tests de adjuntos.

Crean los archivos en memoria, sin guardar nada en disco ni añadir
dependencias: el PDF se escribe a mano (es un formato de texto con una tabla
de offsets) y el Word con python-docx, que ya es dependencia del proyecto.
"""

from io import BytesIO

from docx import Document


def make_pdf(text: str) -> bytes:
    """Crea un PDF mínimo de una página con una línea de texto.

    Solo admite texto ASCII (la fuente estándar Helvetica, sin incrustar, no
    lleva una codificación con tildes fiable). Basta para los tests.

    Args:
        text: Texto de la página, en ASCII.

    Returns:
        El contenido del PDF.
    """
    escaped = text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
    stream = f"BT /F1 12 Tf 72 720 Td ({escaped}) Tj ET".encode("ascii")
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        (
            b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
            b"/Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>"
        ),
        b"<< /Length %d >>\nstream\n" % len(stream) + stream + b"\nendstream",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    pdf = b"%PDF-1.4\n"
    offsets = []
    for number, body in enumerate(objects, start=1):
        offsets.append(len(pdf))
        pdf += b"%d 0 obj\n" % number + body + b"\nendobj\n"
    xref_start = len(pdf)
    pdf += b"xref\n0 %d\n" % (len(objects) + 1)
    pdf += b"0000000000 65535 f \n"
    for offset in offsets:
        pdf += b"%010d 00000 n \n" % offset
    pdf += b"trailer\n<< /Size %d /Root 1 0 R >>\n" % (len(objects) + 1)
    pdf += b"startxref\n%d\n%%%%EOF\n" % xref_start
    return pdf


def make_docx(paragraphs: list[str], table: list[list[str]] | None = None) -> bytes:
    """Crea un Word con párrafos y, opcionalmente, una tabla.

    Args:
        paragraphs: Párrafos del documento, en orden.
        table: Filas de la tabla, cada una con el texto de sus celdas.

    Returns:
        El contenido del .docx.
    """
    document = Document()
    for paragraph in paragraphs:
        document.add_paragraph(paragraph)
    if table:
        word_table = document.add_table(rows=len(table), cols=len(table[0]))
        for row, values in zip(word_table.rows, table):
            for cell, value in zip(row.cells, values):
                cell.text = value
    buffer = BytesIO()
    document.save(buffer)
    return buffer.getvalue()

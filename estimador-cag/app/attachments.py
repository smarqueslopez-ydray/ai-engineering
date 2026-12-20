"""Adjuntos: extracción local del texto de PDF y Word (camino B).

Se eligió extraer el texto en el servicio en lugar de subir el archivo a la
Files API del proveedor (camino A):
- Encaja con Chat Completions sin cambiar de API: el adjunto se convierte en
  texto y entra en el mensaje del usuario como cualquier otro.
- Se prueba sin pagar: la extracción es una función local.
- No ata a un proveedor: el texto vale igual para OpenAI que para Anthropic.
- Se sabe exactamente qué texto llega al modelo.
El coste: se pierde lo que no es texto (diagramas, imágenes, el formato de
las tablas complejas) y un PDF escaneado no tiene texto que extraer.
"""

from io import BytesIO
from pathlib import Path

from docx import Document
from pypdf import PdfReader

# Extensiones admitidas. Se decide por la extensión: el content-type que manda
# el navegador no es fiable. Si el contenido no cuadra con la extensión, la
# lectura falla y se trata como archivo ilegible.
SUPPORTED_EXTENSIONS = (".pdf", ".docx")


class UnsupportedAttachmentError(ValueError):
    """El tipo de archivo no está admitido (el router responde 415)."""


class UnreadableAttachmentError(ValueError):
    """No se pudo extraer texto del archivo (el router responde 422)."""


def _extract_pdf(data: bytes) -> str:
    """Extrae el texto de un PDF, página a página."""
    reader = PdfReader(BytesIO(data))
    pages = [page.extract_text() or "" for page in reader.pages]
    return "\n".join(page.strip() for page in pages if page.strip())


def _extract_docx(data: bytes) -> str:
    """Extrae el texto de un Word: primero los párrafos y luego las tablas.

    python-docx devuelve los párrafos y las tablas por separado. Las tablas se
    añaden fila a fila, con las celdas separadas por " | ", porque las
    especificaciones suelen llevar requisitos, fases o precios en tablas.
    """
    document = Document(BytesIO(data))
    lines = [p.text.strip() for p in document.paragraphs if p.text.strip()]
    for table in document.tables:
        for row in table.rows:
            cells = [cell.text.strip() for cell in row.cells]
            if any(cells):
                lines.append(" | ".join(cells))
    return "\n".join(lines)


def extract_text(filename: str, data: bytes) -> str:
    """Extrae el texto de un adjunto PDF o Word.

    Args:
        filename: Nombre del archivo, con su extensión.
        data: Contenido del archivo.

    Returns:
        El texto del archivo, sin líneas vacías.

    Raises:
        UnsupportedAttachmentError: Si la extensión no es .pdf ni .docx (por
            ejemplo, un .doc antiguo, una imagen o un .txt).
        UnreadableAttachmentError: Si el archivo está dañado, no es lo que
            dice su extensión o no tiene texto (un PDF escaneado).
    """
    extension = Path(filename).suffix.lower()
    if extension not in SUPPORTED_EXTENSIONS:
        raise UnsupportedAttachmentError(
            f"El adjunto '{filename}' no es de un tipo admitido. Tipos "
            f"admitidos: {', '.join(SUPPORTED_EXTENSIONS)}."
        )
    try:
        text = _extract_pdf(data) if extension == ".pdf" else _extract_docx(data)
    except Exception as exc:
        # pypdf y python-docx lanzan errores distintos según el fallo
        # (archivo truncado, no es un zip, no es un PDF...): todos significan
        # que no se pudo leer.
        raise UnreadableAttachmentError(
            f"No se pudo leer el adjunto '{filename}': el archivo está dañado "
            "o no es lo que dice su extensión."
        ) from exc
    if not text:
        raise UnreadableAttachmentError(
            f"El adjunto '{filename}' no tiene texto extraíble (si es un PDF "
            "escaneado, es una imagen: este servicio solo lee texto)."
        )
    return text


def build_transcript(transcript: str, attachments: list[tuple[str, str]]) -> str:
    """Concatena a la transcripción el texto de los adjuntos.

    Cada adjunto va tras un separador claro con su nombre, para que el modelo
    sepa de dónde sale cada parte. Todo acaba dentro del bloque <transcript>
    del prompt, que avisa al modelo de que es contenido del cliente y no
    instrucciones (protección frente a prompt injection).

    Args:
        transcript: Lo que escribió el usuario en este turno.
        attachments: Pares (nombre del archivo, texto extraído).

    Returns:
        La transcripción con los adjuntos detrás, o la transcripción tal cual
        si no hay adjuntos.
    """
    parts = [transcript]
    for filename, text in attachments:
        parts.append(f"--- attachment: {filename} ---\n{text}")
    return "\n\n".join(parts)

"""
Módulo para exportar uno o varios correos seleccionados a un documento de
Word (.docx), incluyendo remitente, asunto y cuerpo del mensaje.
"""

from docx import Document
from docx.shared import Pt
from docx.enum.text import WD_ALIGN_PARAGRAPH


class ErrorExportarCorreos(Exception):
    """Error al exportar correos a un documento de Word."""


def exportar_correos_a_word(correos: list, ruta_salida: str):
    """
    Crea un documento de Word con el detalle de cada correo en `correos`
    (una lista de objetos Correo, ver email_utils.py): remitente, asunto,
    fecha y cuerpo del mensaje. Cada correo queda en su propia sección,
    separado por una línea divisoria.
    """
    if not correos:
        raise ErrorExportarCorreos("No hay correos seleccionados para exportar.")

    doc = Document()

    titulo = doc.add_heading("Correos exportados", level=1)
    titulo.alignment = WD_ALIGN_PARAGRAPH.CENTER

    for i, correo in enumerate(correos):
        doc.add_heading(correo.asunto or "(Sin asunto)", level=2)

        p_remitente = doc.add_paragraph()
        p_remitente.add_run("De: ").bold = True
        p_remitente.add_run(f"{correo.remitente} <{correo.remitente_correo}>")

        p_fecha = doc.add_paragraph()
        p_fecha.add_run("Fecha: ").bold = True
        p_fecha.add_run(correo.fecha or "")

        p_asunto = doc.add_paragraph()
        p_asunto.add_run("Asunto: ").bold = True
        p_asunto.add_run(correo.asunto or "(Sin asunto)")

        p_estado = doc.add_paragraph()
        p_estado.add_run("Estado: ").bold = True
        p_estado.add_run("Respondido" if getattr(correo, "respondido", False) else "Pendiente")

        doc.add_paragraph("")
        p_cuerpo_titulo = doc.add_paragraph()
        p_cuerpo_titulo.add_run("Mensaje:").bold = True
        p_cuerpo = doc.add_paragraph(correo.cuerpo or "")
        p_cuerpo.paragraph_format.space_after = Pt(12)

        if i < len(correos) - 1:
            separador = doc.add_paragraph("─" * 40)
            separador.alignment = WD_ALIGN_PARAGRAPH.CENTER

    try:
        doc.save(ruta_salida)
    except OSError as e:
        raise ErrorExportarCorreos(f"No se pudo guardar el archivo: {e}") from e

    return ruta_salida

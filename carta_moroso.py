"""
Módulo para generar las cartas de moroso en Word (.docx) y convertirlas a
PDF, y para generar un listado en Word con todos los morosos.

Funciona con una plantilla editable: un documento de Word con marcadores
de texto como {{NOMBRE}}, {{APTO}}, {{IDENTIFICACION}} y {{MONTO_MORA}}
que la administradora puede abrir en Word y modificar a su gusto (cambiar
el texto, agregar un logo, cambiar la firma, etc.) sin tocar el código
del programa. El programa toma esa plantilla y reemplaza los marcadores
por los datos de cada residente moroso.

Si la plantilla no existe todavía, el programa crea una por defecto la
primera vez que se necesita.
"""

import os
import sys
from datetime import datetime

from docx import Document
from docx.shared import Pt, Cm
from docx.enum.text import WD_ALIGN_PARAGRAPH

import config
from utilidades import formatear_monto

MARCADORES_DISPONIBLES = [
    "{{NOMBRE}}", "{{APTO}}", "{{IDENTIFICACION}}", "{{MONTO_MORA}}", "{{FECHA}}",
    "{{NOMBRE_CONJUNTO}}",
]


class ErrorCartaMoroso(Exception):
    """Error al crear o generar una carta de moroso."""


def _insertar_logo(doc: Document, ruta_logo: str):
    """Inserta el logo centrado al inicio del documento, si el archivo
    existe y es una imagen válida. Si no, no hace nada (no interrumpe la
    creación de la plantilla)."""
    if not ruta_logo or not os.path.exists(ruta_logo):
        return
    try:
        parrafo_logo = doc.add_paragraph()
        parrafo_logo.alignment = WD_ALIGN_PARAGRAPH.CENTER
        parrafo_logo.add_run().add_picture(ruta_logo, width=Cm(config.ANCHO_LOGO_DOCUMENTOS_CM))
    except Exception:  # pylint: disable=broad-exception-caught
        # Un logo dañado o en un formato no soportado no debe impedir que
        # se cree la plantilla: simplemente se omite.
        pass


def crear_plantilla_default(ruta_plantilla: str, ruta_logo: str = None):
    """Crea el documento de Word por defecto con los marcadores, listo
    para que la administradora lo edite a su gusto. Si se indica
    `ruta_logo`, lo inserta centrado al inicio del documento."""
    carpeta = os.path.dirname(ruta_plantilla)
    if carpeta:
        os.makedirs(carpeta, exist_ok=True)

    doc = Document()

    seccion = doc.sections[0]
    seccion.left_margin = Cm(2.5)
    seccion.right_margin = Cm(2.5)
    seccion.top_margin = Cm(2.5)
    seccion.bottom_margin = Cm(2.5)

    estilo_normal = doc.styles["Normal"]
    estilo_normal.font.name = "Calibri"
    estilo_normal.font.size = Pt(11)

    _insertar_logo(doc, ruta_logo)

    titulo = doc.add_heading("{{NOMBRE_CONJUNTO}}", level=1)
    titulo.alignment = WD_ALIGN_PARAGRAPH.CENTER

    doc.add_paragraph("Fecha: {{FECHA}}")
    doc.add_paragraph("")

    doc.add_paragraph("Señor(a):")
    doc.add_paragraph("{{NOMBRE}}")
    doc.add_paragraph("Identificación: {{IDENTIFICACION}}")
    doc.add_paragraph("Apartamento/Casa: {{APTO}}")
    doc.add_paragraph("")

    subtitulo = doc.add_paragraph()
    corrida = subtitulo.add_run("Asunto: Aviso de cartera vencida - cuota de administración")
    corrida.bold = True
    doc.add_paragraph("")

    cuerpo1 = doc.add_paragraph(
        "Reciba un cordial saludo. Por medio de la presente, la administración del "
        "conjunto residencial {{NOMBRE_CONJUNTO}} le informa que, a la fecha, su "
        "unidad {{APTO}} presenta una cartera pendiente por concepto de cuotas de "
        "administración, por un valor de {{MONTO_MORA}}."
    )
    cuerpo1.paragraph_format.space_after = Pt(12)

    cuerpo2 = doc.add_paragraph(
        "Le solicitamos ponerse al día con este valor a la mayor brevedad posible, "
        "con el fin de evitar recargos adicionales por mora y posibles acciones de "
        "cobro. Si ya realizó el pago o tiene alguna inquietud sobre este aviso, por "
        "favor comuníquese con la administración para aclarar la situación."
    )
    cuerpo2.paragraph_format.space_after = Pt(12)

    doc.add_paragraph("Agradecemos su atención y pronta gestión.")
    doc.add_paragraph("")
    doc.add_paragraph("Atentamente,")
    doc.add_paragraph("Administración - {{NOMBRE_CONJUNTO}}")

    doc.save(ruta_plantilla)


def _reemplazar_marcadores_en_parrafo(parrafo, valores: dict):
    """Reemplaza los marcadores {{...}} dentro de un párrafo, incluso si
    Word dividió el texto en varios 'runs' (esto pasa seguido cuando el
    documento fue editado, por el corrector ortográfico de Word)."""
    texto_completo = "".join(run.text for run in parrafo.runs)
    if "{{" not in texto_completo:
        return

    texto_nuevo = texto_completo
    for marcador, valor in valores.items():
        texto_nuevo = texto_nuevo.replace(marcador, valor)

    if texto_nuevo == texto_completo:
        return

    # Se deja el texto reemplazado en el primer run (conservando su
    # formato: negrita, tamaño, fuente, etc.) y se vacían los demás.
    if parrafo.runs:
        parrafo.runs[0].text = texto_nuevo
        for run in parrafo.runs[1:]:
            run.text = ""


def _reemplazar_marcadores_en_documento(doc: Document, valores: dict):
    for parrafo in doc.paragraphs:
        _reemplazar_marcadores_en_parrafo(parrafo, valores)

    # También se reemplazan marcadores dentro de tablas, por si la
    # administradora personaliza la plantilla usando una tabla.
    for tabla in doc.tables:
        for fila in tabla.rows:
            for celda in fila.cells:
                for parrafo in celda.paragraphs:
                    _reemplazar_marcadores_en_parrafo(parrafo, valores)

    for seccion in doc.sections:
        for parrafo in seccion.header.paragraphs:
            _reemplazar_marcadores_en_parrafo(parrafo, valores)
        for parrafo in seccion.footer.paragraphs:
            _reemplazar_marcadores_en_parrafo(parrafo, valores)


def generar_carta_moroso(residente: dict, ruta_plantilla: str = None,
                          carpeta_salida: str = None,
                          nombre_conjunto: str = None,
                          ruta_logo: str = None) -> str:
    """
    Genera la carta de moroso en Word para un residente, a partir de la
    plantilla configurada. Devuelve la ruta del archivo .docx generado.

    Si la plantilla todavía no existe, se crea automáticamente con el
    logo indicado (si hay uno configurado); si ya existía, no se toca
    (para no perder personalizaciones que la administradora haya hecho).
    """
    ruta_plantilla = ruta_plantilla or config.RUTA_PLANTILLA_MOROSO_DEFECTO
    carpeta_salida = carpeta_salida or config.CARPETA_CARTAS
    nombre_conjunto = nombre_conjunto or config.NOMBRE_CONJUNTO

    if not os.path.exists(ruta_plantilla):
        crear_plantilla_default(ruta_plantilla, ruta_logo)

    try:
        doc = Document(ruta_plantilla)
    except Exception as e:
        raise ErrorCartaMoroso(
            f"No se pudo abrir la plantilla de carta '{ruta_plantilla}'. "
            f"Verifica que sea un archivo .docx válido: {e}"
        ) from e

    valores = {
        "{{NOMBRE}}": residente.get("Propietario", ""),
        "{{APTO}}": str(residente.get("Apto", "")),
        "{{IDENTIFICACION}}": str(residente.get("Identificacion", "")),
        "{{MONTO_MORA}}": formatear_monto(residente.get("Saldo", "")),
        "{{FECHA}}": datetime.now().strftime("%d/%m/%Y"),
        "{{NOMBRE_CONJUNTO}}": nombre_conjunto,
    }

    _reemplazar_marcadores_en_documento(doc, valores)

    os.makedirs(carpeta_salida, exist_ok=True)
    apto_seguro = "".join(c for c in str(residente.get("Apto", "")) if c.isalnum() or c in "-_") or "sinapto"
    nombre_seguro = "".join(
        c for c in str(residente.get("Propietario", "")) if c.isalnum() or c in " -_"
    ).strip() or "residente"
    nombre_archivo = f"{apto_seguro}_{nombre_seguro}_moroso.docx".replace(" ", "_")
    ruta_salida = os.path.join(carpeta_salida, nombre_archivo)

    try:
        doc.save(ruta_salida)
    except OSError as e:
        raise ErrorCartaMoroso(f"No se pudo guardar la carta generada: {e}") from e

    return ruta_salida


# ---------------------------------------------------------------------- #
# Conversión a PDF (para enviar por correo o imprimir)
# ---------------------------------------------------------------------- #
class _EscritorNulo:
    """Destino de escritura que no hace nada. Se usa para reemplazar
    sys.stdout/sys.stderr solo cuando valen None (pasa en un .exe
    empaquetado en modo ventana, sin consola): la barra de progreso que
    usa 'docx2pdf' internamente intenta escribir ahí y, si no existe,
    revienta con un error que no tiene nada que ver con la conversión
    en sí."""
    def write(self, _texto):
        pass

    def flush(self):
        pass


def _convertir_docx_a_pdf(ruta_docx: str, ruta_pdf: str):
    """Convierte un .docx a PDF usando Microsoft Word (a través de la
    librería 'docx2pdf', que lo controla por automatización COM en
    Windows). Requiere que Word esté instalado en este computador."""
    from docx2pdf import convert  # import perezoso: si falla, degrada con gracia

    stdout_previo, stderr_previo = sys.stdout, sys.stderr
    if sys.stdout is None:
        sys.stdout = _EscritorNulo()
    if sys.stderr is None:
        sys.stderr = _EscritorNulo()
    try:
        convert(ruta_docx, ruta_pdf)
    finally:
        sys.stdout, sys.stderr = stdout_previo, stderr_previo


def generar_carta_moroso_pdf(residente: dict, ruta_plantilla: str = None,
                              carpeta_salida: str = None,
                              nombre_conjunto: str = None,
                              ruta_logo: str = None) -> tuple[str, str | None]:
    """
    Genera la carta de moroso y la entrega en PDF (el formato pensado para
    enviar por correo o imprimir), en vez del .docx editable.

    Internamente arma primero el .docx a partir de la plantilla (igual que
    generar_carta_moroso) y lo convierte a PDF con Microsoft Word. Si Word
    no está instalado en este computador (o la conversión falla por
    cualquier otro motivo), la carta se conserva en Word como respaldo en
    vez de perderse.

    Devuelve (ruta_final, advertencia):
      - Si la conversión salió bien: ruta_final es la ruta del .pdf y
        advertencia es None.
      - Si no se pudo convertir: ruta_final es la ruta del .docx generado
        y advertencia trae el motivo, para mostrárselo a la administradora
        sin interrumpir el flujo por completo.
    """
    ruta_docx = generar_carta_moroso(residente, ruta_plantilla, carpeta_salida, nombre_conjunto, ruta_logo)
    ruta_pdf = os.path.splitext(ruta_docx)[0] + ".pdf"

    try:
        _convertir_docx_a_pdf(ruta_docx, ruta_pdf)
        if not os.path.exists(ruta_pdf):
            raise ErrorCartaMoroso("La conversión no generó el archivo PDF esperado.")
    except Exception as e:  # pylint: disable=broad-exception-caught
        # Cualquier falla de la conversión (Word no instalado, COM no
        # disponible, etc.) no debe perder la carta ya generada en Word.
        advertencia = (
            "No se pudo convertir la carta a PDF (se necesita Microsoft Word instalado "
            f"en este computador). Se generó en Word como respaldo. Detalle: {e}"
        )
        return ruta_docx, advertencia

    try:
        os.remove(ruta_docx)
    except OSError:
        pass  # no es crítico si no se pudo borrar el .docx intermedio

    return ruta_pdf, None


# ---------------------------------------------------------------------- #
# Listado de morosos: una tabla en Word con Apto, Propietario y Saldo
# ---------------------------------------------------------------------- #
def generar_listado_morosos_word(morosos: list[dict], carpeta_salida: str = None,
                                  nombre_conjunto: str = None,
                                  ruta_logo: str = None) -> str:
    """
    Genera un Word con una tabla simple de todos los residentes morosos
    (Apto, Propietario y el monto que deben), para que la administradora
    tenga de un vistazo el listado completo sin tener que revisar el grid
    uno por uno ni abrir una carta por persona.
    """
    if not morosos:
        raise ErrorCartaMoroso("No hay residentes morosos para incluir en el listado.")

    carpeta_salida = carpeta_salida or config.CARPETA_CARTAS
    nombre_conjunto = nombre_conjunto or config.NOMBRE_CONJUNTO
    os.makedirs(carpeta_salida, exist_ok=True)

    doc = Document()

    seccion = doc.sections[0]
    seccion.left_margin = Cm(2.5)
    seccion.right_margin = Cm(2.5)
    seccion.top_margin = Cm(2.5)
    seccion.bottom_margin = Cm(2.5)

    estilo_normal = doc.styles["Normal"]
    estilo_normal.font.name = "Calibri"
    estilo_normal.font.size = Pt(11)

    _insertar_logo(doc, ruta_logo)

    titulo = doc.add_heading(f"Listado de morosos - {nombre_conjunto}", level=1)
    titulo.alignment = WD_ALIGN_PARAGRAPH.CENTER

    doc.add_paragraph(f"Fecha: {datetime.now().strftime('%d/%m/%Y')}")
    doc.add_paragraph(f"Total de morosos: {len(morosos)}")
    doc.add_paragraph("")

    tabla = doc.add_table(rows=1, cols=3)
    tabla.style = "Light Grid Accent 1"
    encabezados = tabla.rows[0].cells
    encabezados[0].text = "Apto"
    encabezados[1].text = "Propietario"
    encabezados[2].text = "Monto que debe"
    for celda in encabezados:
        for parrafo in celda.paragraphs:
            for run in parrafo.runs:
                run.bold = True

    for residente in morosos:
        fila = tabla.add_row().cells
        fila[0].text = str(residente.get("Apto", ""))
        fila[1].text = residente.get("Propietario", "")
        fila[2].text = formatear_monto(residente.get("Saldo", ""))

    fecha_archivo = datetime.now().strftime("%Y%m%d")
    ruta_salida = os.path.join(carpeta_salida, f"Listado_morosos_{fecha_archivo}.docx")

    try:
        doc.save(ruta_salida)
    except OSError as e:
        raise ErrorCartaMoroso(f"No se pudo guardar el listado: {e}") from e

    return ruta_salida

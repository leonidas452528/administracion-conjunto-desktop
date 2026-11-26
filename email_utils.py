"""
Módulo para leer y enviar correos usando Gmail (IMAP para leer, SMTP para enviar).

El cliente debe usar una "contraseña de aplicación" de Gmail, NO su contraseña
normal. Se genera en:
https://myaccount.google.com/apppasswords
(requiere tener activada la verificación en 2 pasos).
"""

# pylint: disable=broad-exception-caught
# Al leer correos reales de una bandeja de entrada nos podemos encontrar
# con mensajes mal formados, codificaciones inválidas o encabezados de
# fecha no estándar. Se capturan estas excepciones a propósito para que
# un solo correo problemático no haga fallar la carga de toda la bandeja.

import imaplib
import mimetypes
import re
import smtplib
import email
from email.header import decode_header
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.mime.application import MIMEApplication
from email.utils import parsedate_to_datetime
from dataclasses import dataclass
from typing import Optional

import config


@dataclass
class Correo:
    """Representa un correo leído de la bandeja de entrada."""
    uid: str
    remitente: str
    remitente_correo: str
    asunto: str
    fecha: str
    cuerpo: str
    resumen: str = ""
    respondido: bool = False


class ErrorCorreo(Exception):
    """Error genérico para problemas de conexión o autenticación de correo."""


def _decodificar(valor) -> str:
    """Decodifica encabezados de correo que pueden venir en distintos encodings."""
    if not valor:
        return ""
    partes = decode_header(valor)
    resultado = ""
    for texto, codificacion in partes:
        if isinstance(texto, bytes):
            try:
                resultado += texto.decode(codificacion or "utf-8", errors="replace")
            except (LookupError, TypeError):
                resultado += texto.decode("utf-8", errors="replace")
        else:
            resultado += texto
    return resultado


def _extraer_correo(remitente_completo: str) -> str:
    """Extrae solo la dirección de correo de un campo 'Nombre <correo@dominio.com>'."""
    if "<" in remitente_completo and ">" in remitente_completo:
        return remitente_completo.split("<")[1].split(">")[0].strip()
    return remitente_completo.strip()


def _decodificar_parte(parte: email.message.Message) -> str:
    """Decodifica el contenido de una parte del correo según su charset.
    Devuelve '' si la parte no se puede decodificar (por ejemplo, un
    adjunto binario o una codificación corrupta)."""
    try:
        contenido = parte.get_payload(decode=True)
        if contenido is None:
            return ""
        charset = parte.get_content_charset() or "utf-8"
        return contenido.decode(charset, errors="replace")
    except Exception:
        return ""


def _texto_desde_partes_multipart(mensaje: email.message.Message) -> tuple[str, str]:
    """Recorre las partes de un correo multipart y devuelve (texto_plano, html)."""
    cuerpo_texto = ""
    cuerpo_html = ""
    for parte in mensaje.walk():
        disposicion = str(parte.get("Content-Disposition") or "")
        if "attachment" in disposicion:
            continue
        tipo = parte.get_content_type()
        if tipo == "text/plain" and not cuerpo_texto:
            cuerpo_texto = _decodificar_parte(parte)
        elif tipo == "text/html" and not cuerpo_html:
            cuerpo_html = _decodificar_parte(parte)
    return cuerpo_texto, cuerpo_html


def _texto_desde_mensaje_simple(mensaje: email.message.Message) -> tuple[str, str]:
    """Igual que `_texto_desde_partes_multipart`, pero para un correo sin
    partes (un solo bloque de texto o de HTML)."""
    texto = _decodificar_parte(mensaje)
    if mensaje.get_content_type() == "text/html":
        return "", texto
    return texto, ""


def _limpiar_html(html: str) -> str:
    """Convierte HTML simple en texto plano legible, quitando etiquetas."""
    limpio = re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", html, flags=re.S | re.I)
    limpio = re.sub(r"<[^>]+>", " ", limpio)
    limpio = re.sub(r"\s+", " ", limpio)
    return limpio.strip()


def _extraer_cuerpo(mensaje: email.message.Message) -> str:
    """Obtiene el texto plano del correo (si solo hay HTML, se limpian las etiquetas)."""
    if mensaje.is_multipart():
        cuerpo_texto, cuerpo_html = _texto_desde_partes_multipart(mensaje)
    else:
        cuerpo_texto, cuerpo_html = _texto_desde_mensaje_simple(mensaje)

    if cuerpo_texto.strip():
        return cuerpo_texto.strip()
    if cuerpo_html.strip():
        return _limpiar_html(cuerpo_html)
    return "(Este correo no tiene contenido de texto legible)"


class ClienteCorreo:
    """Encapsula la conexión IMAP/SMTP con Gmail para una sesión del programa."""

    def __init__(self, correo: str, contrasena_app: str):
        self.correo = correo
        self.contrasena_app = contrasena_app

    def verificar_conexion(self):
        """Intenta conectar a IMAP y SMTP solo para validar las credenciales."""
        try:
            imap = imaplib.IMAP4_SSL(config.IMAP_SERVER, config.IMAP_PORT)
            imap.login(self.correo, self.contrasena_app)
            imap.logout()
        except imaplib.IMAP4.error as e:
            raise ErrorCorreo(
                "No se pudo conectar por IMAP. Verifica el correo y la "
                "contraseña de aplicación (no la contraseña normal de Gmail)."
            ) from e

        try:
            smtp = smtplib.SMTP_SSL(config.SMTP_SERVER, config.SMTP_PORT)
            smtp.login(self.correo, self.contrasena_app)
            smtp.quit()
        except smtplib.SMTPException as e:
            raise ErrorCorreo(
                "No se pudo conectar por SMTP. Verifica el correo y la "
                "contraseña de aplicación."
            ) from e

    def cargar_correos(self, cantidad: int = None, solo_no_leidos: bool = False) -> list:
        """Lee los correos más recientes de la bandeja de entrada."""
        cantidad = cantidad or config.CANTIDAD_CORREOS_POR_DEFECTO
        correos = []
        try:
            imap = imaplib.IMAP4_SSL(config.IMAP_SERVER, config.IMAP_PORT)
            imap.login(self.correo, self.contrasena_app)
            imap.select("INBOX")

            criterio = "UNSEEN" if solo_no_leidos else "ALL"
            estado, datos = imap.search(None, criterio)
            if estado != "OK":
                raise ErrorCorreo("No se pudo buscar en la bandeja de entrada.")

            ids = datos[0].split()
            ids = ids[-cantidad:] if cantidad else ids
            ids.reverse()  # los más recientes primero

            for id_correo in ids:
                estado, msg_data = imap.fetch(id_correo, "(RFC822)")
                if estado != "OK" or not msg_data or msg_data[0] is None:
                    continue
                mensaje_bytes = msg_data[0][1]
                mensaje = email.message_from_bytes(mensaje_bytes)

                asunto = _decodificar(mensaje.get("Subject"))
                remitente_completo = _decodificar(mensaje.get("From"))
                remitente_correo = _extraer_correo(mensaje.get("From") or "")
                fecha_raw = mensaje.get("Date")
                try:
                    fecha = parsedate_to_datetime(fecha_raw).strftime("%Y-%m-%d %H:%M")
                except Exception:
                    fecha = fecha_raw or ""

                cuerpo = _extraer_cuerpo(mensaje)

                correos.append(Correo(
                    uid=id_correo.decode(),
                    remitente=remitente_completo or remitente_correo,
                    remitente_correo=remitente_correo,
                    asunto=asunto or "(Sin asunto)",
                    fecha=fecha,
                    cuerpo=cuerpo,
                ))

            imap.logout()
        except imaplib.IMAP4.error as e:
            raise ErrorCorreo(
                "Error al leer la bandeja de entrada. Verifica tus credenciales."
            ) from e

        return correos

    def enviar_correo(self, destinatario: str, asunto: str, cuerpo: str,
                       archivo_adjunto: Optional[str] = None):
        """Envía un correo simple, opcionalmente con un archivo adjunto
        (PDF, Word, etc. - el tipo se detecta según la extensión)."""
        try:
            mensaje = MIMEMultipart()
            mensaje["From"] = self.correo
            mensaje["To"] = destinatario
            mensaje["Subject"] = asunto
            mensaje.attach(MIMEText(cuerpo, "plain", "utf-8"))

            if archivo_adjunto:
                tipo, _ = mimetypes.guess_type(archivo_adjunto)
                subtipo = tipo.split("/")[-1] if tipo else "octet-stream"
                with open(archivo_adjunto, "rb") as f:
                    adjunto = MIMEApplication(f.read(), _subtype=subtipo)
                    nombre_archivo = archivo_adjunto.split("/")[-1].split("\\")[-1]
                    adjunto.add_header(
                        "Content-Disposition", "attachment", filename=nombre_archivo
                    )
                    mensaje.attach(adjunto)

            smtp = smtplib.SMTP_SSL(config.SMTP_SERVER, config.SMTP_PORT)
            smtp.login(self.correo, self.contrasena_app)
            smtp.sendmail(self.correo, destinatario, mensaje.as_string())
            smtp.quit()
        except smtplib.SMTPException as e:
            raise ErrorCorreo(f"No se pudo enviar el correo a {destinatario}: {e}") from e
        except FileNotFoundError as e:
            raise ErrorCorreo(f"No se encontró el archivo adjunto: {archivo_adjunto}") from e

    def responder_correo(self, correo_original: Correo, texto_mensaje: str = None):
        """Responde al remitente de un correo. Si no se indica `texto_mensaje`,
        se usa el mensaje automático de 'recibido' por defecto; si se indica,
        se envía ese texto (mensaje personalizado escrito por la administradora)."""
        cuerpo = texto_mensaje if texto_mensaje is not None else config.MENSAJE_RESPUESTA_AUTOMATICA
        asunto_respuesta = f"Re: {correo_original.asunto}"
        self.enviar_correo(
            destinatario=correo_original.remitente_correo,
            asunto=asunto_respuesta,
            cuerpo=cuerpo,
        )

    def responder_recibido(self, correo_original: Correo):
        """Envía la respuesta automática de 'mensaje recibido' al remitente de un correo.
        Se conserva por compatibilidad; internamente usa responder_correo()."""
        self.responder_correo(correo_original)

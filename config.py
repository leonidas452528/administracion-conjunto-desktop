"""
Configuración general de la aplicación.
"""

import os
import sys


def _directorio_base() -> str:
    """Carpeta donde vive el programa: junto al .exe cuando está
    empaquetado con PyInstaller, o junto a este archivo config.py cuando
    se corre desde el código fuente con 'python main.py'.

    Todas las rutas relativas del programa (residentes.xlsx, plantillas/,
    logo/, cartas_generadas/) se calculan a partir de aquí en vez de
    depender del directorio de trabajo actual del proceso: ese directorio
    no siempre queda en la carpeta del .exe (depende de cómo se creó el
    acceso directo o desde dónde se abrió en Windows), lo que hacía que
    las carpetas y archivos se crearan en un lugar inesperado — por
    ejemplo, la carta de moroso se generaba "bien" según el programa pero
    la carpeta 'cartas_generadas' no aparecía junto al .exe."""
    if getattr(sys, "frozen", False):
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.abspath(__file__))


DIRECTORIO_BASE = _directorio_base()

# Servidores de Gmail (no es necesario cambiarlos si el correo del cliente es Gmail)
IMAP_SERVER = "imap.gmail.com"
IMAP_PORT = 993
SMTP_SERVER = "smtp.gmail.com"
SMTP_PORT = 465

# Cuántos correos se cargan por defecto al presionar "Cargar correos"
CANTIDAD_CORREOS_POR_DEFECTO = 15

# Mensaje de respuesta automática (se puede editar libremente)
MENSAJE_RESPUESTA_AUTOMATICA = (
    "Hola,\n\n"
    "Hemos recibido tu mensaje y muy pronto será atendido por la administración "
    "del conjunto residencial.\n\n"
    "Gracias por tu paciencia.\n\n"
    "Atentamente,\n"
    "Administración del Conjunto Residencial"
)

# Nombre del conjunto residencial, usado en el PDF y en los correos.
# El cliente puede cambiar este valor por el nombre real de su conjunto.
NOMBRE_CONJUNTO = "Conjunto Residencial"

# Archivo por defecto donde se guardan los datos de los residentes
ARCHIVO_RESIDENTES_DEFECTO = os.path.join(DIRECTORIO_BASE, "residentes.xlsx")

# Carpeta donde se guardan las cartas de moroso generadas en Word
CARPETA_CARTAS = os.path.join(DIRECTORIO_BASE, "cartas_generadas")

# Plantilla de Word (editable por la administradora) usada para generar
# las cartas de moroso. Si no existe, el programa la crea automáticamente
# con un modelo por defecto la primera vez que se necesita.
RUTA_PLANTILLA_MOROSO_DEFECTO = os.path.join(DIRECTORIO_BASE, "plantillas", "carta_moroso.docx")

# Valores posibles del estado de un residente en el grid. Ya no se eligen
# manualmente: se calculan automáticamente comparando "Saldo" contra el
# rango de mora que define la administradora (ver más abajo).
ESTADO_AL_DIA = "Al día"
ESTADO_MOROSO = "Moroso"
ESTADOS_RESIDENTE = [ESTADO_AL_DIA, ESTADO_MOROSO]

# Rango de mora por defecto: monto a partir del cual (incluido) un
# residente pasa automáticamente a estado "Moroso". La administradora
# puede cambiarlo desde la pestaña Plantilla / Administración.
RANGO_MORA_DEFECTO = 1000000

# Nombre del servicio usado para guardar la contraseña de aplicación de
# Gmail en el almacén seguro de credenciales del sistema operativo (vía
# 'keyring').
SERVICIO_KEYRING = "administracion_conjunto"
# La contraseña de Gmail se guarda con el propio correo como "usuario"
# dentro de keyring (con este prefijo para no chocar con otras entradas),
# ya que puede haber una cuenta distinta guardada en cada computador.
PREFIJO_KEYRING_GMAIL = "gmail_password:"

# Carpeta donde se guarda la configuración local no sensible (plantillas
# de mensaje guardadas, últimas rutas usadas, el correo Gmail recordado,
# la ruta del logo, etc.)
CARPETA_CONFIG_USUARIO = ".administracion_conjunto"
ARCHIVO_CONFIG_LOCAL = "config_local.json"

# Plantilla de mensaje que se ofrece por defecto para responder correos
NOMBRE_PLANTILLA_MENSAJE_DEFECTO = "Recibido (predeterminado)"

# Carpeta donde se guarda una copia del logo del conjunto que la
# administradora carga desde la pestaña Configuración (así el programa no
# depende de que el archivo original siga en su ubicación de origen).
CARPETA_LOGO = os.path.join(DIRECTORIO_BASE, "logo")

# Tamaño máximo (en píxeles) al que se muestra el logo dentro de la
# interfaz y dentro del PDF/carta generados, para que un logo muy grande
# no rompa el diseño.
ANCHO_LOGO_VISTA_PREVIA = 160
ALTO_LOGO_VISTA_PREVIA = 100
ANCHO_LOGO_DOCUMENTOS_CM = 3.0

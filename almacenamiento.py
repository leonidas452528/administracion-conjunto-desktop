"""
Módulo de almacenamiento persistente en el computador de la administradora.

Se separan dos tipos de datos, siguiendo buenas prácticas de seguridad:

  - Datos sensibles (la contraseña de aplicación de Gmail): se guardan
    cifrados en el almacén de credenciales del sistema operativo usando
    la librería 'keyring' (Credential Locker en Windows, Llavero en
    macOS, Secret Service en Linux). Nunca se escriben en texto plano en
    disco.

  - Datos no sensibles (el correo Gmail recordado, plantillas de mensaje
    guardadas, nombre del conjunto, la ruta del logo, últimas rutas
    usadas): se guardan en un archivo JSON simple en la carpeta personal
    del usuario. El correo Gmail en sí no es secreto (es solo una
    dirección), por eso va aquí; lo que sí es sensible es su contraseña,
    que va únicamente en keyring.
"""

# pylint: disable=import-outside-toplevel
# 'keyring' se importa dentro de cada función (no al inicio del archivo) a
# propósito: así, si en el computador de la administradora esa librería o
# su backend no están disponibles, el resto del programa (correos, grid de
# residentes, PDF, etc.) sigue funcionando igual; solo se pierde el
# guardado permanente de la API key, degradando con gracia en vez de
# hacer fallar el programa completo al iniciar.
#
# pylint: disable=broad-exception-caught
# 'keyring' puede lanzar distintos tipos de excepción según el sistema
# operativo y el backend (RuntimeError, errores propios de la librería,
# etc.). Se capturan todas a propósito para convertirlas en un mensaje
# claro para la administradora o en una degradación silenciosa.

import json
from pathlib import Path

import config


class ErrorAlmacenamiento(Exception):
    """Error al leer o escribir la configuración persistente."""


# ---------------------------------------------------------------------- #
# Credenciales de Gmail (dato sensible) -> keyring + correo recordado en JSON
# ---------------------------------------------------------------------- #
def guardar_credenciales_gmail(correo: str, contrasena_app: str):
    """Guarda el correo y la contraseña de aplicación de Gmail de forma
    permanente: la contraseña cifrada en el almacén seguro del sistema
    operativo, y el correo (que no es un dato sensible) en la
    configuración local, para saber cuál contraseña buscar al abrir el
    programa de nuevo."""
    try:
        import keyring
        keyring.set_password(
            config.SERVICIO_KEYRING, config.PREFIJO_KEYRING_GMAIL + correo, contrasena_app
        )
    except Exception as e:
        raise ErrorAlmacenamiento(
            "No se pudo guardar la contraseña de Gmail en el almacén seguro del "
            f"sistema operativo: {e}\n\n"
            "En Linux esto requiere un gestor de llaves activo (por ejemplo "
            "GNOME Keyring o KWallet). Si no está disponible, puedes instalar "
            "una alternativa con: pip install keyrings.alt"
        ) from e
    actualizar_valor("correo_gmail", correo)


def obtener_credenciales_gmail() -> tuple[str, str]:
    """Devuelve (correo, contraseña) guardados previamente. Si no hay nada
    guardado o el almacén seguro no está disponible, devuelve ("", "")."""
    correo = cargar_configuracion().get("correo_gmail", "")
    if not correo:
        return "", ""
    try:
        import keyring
        contrasena = keyring.get_password(
            config.SERVICIO_KEYRING, config.PREFIJO_KEYRING_GMAIL + correo
        ) or ""
    except Exception:
        contrasena = ""
    return correo, contrasena


def eliminar_credenciales_gmail():
    """Elimina la contraseña de Gmail guardada (si existe) y olvida el
    correo recordado."""
    correo = cargar_configuracion().get("correo_gmail", "")
    if correo:
        try:
            import keyring
            keyring.delete_password(config.SERVICIO_KEYRING, config.PREFIJO_KEYRING_GMAIL + correo)
        except Exception:
            pass  # No había ninguna guardada, o el almacén no está disponible.
    actualizar_valor("correo_gmail", "")


# ---------------------------------------------------------------------- #
# Configuración local no sensible -> archivo JSON
# ---------------------------------------------------------------------- #
def _ruta_archivo_config() -> Path:
    carpeta = Path.home() / config.CARPETA_CONFIG_USUARIO
    carpeta.mkdir(parents=True, exist_ok=True)
    return carpeta / config.ARCHIVO_CONFIG_LOCAL


def _configuracion_por_defecto() -> dict:
    return {
        "mensajes_guardados": [
            {
                "nombre": config.NOMBRE_PLANTILLA_MENSAJE_DEFECTO,
                "texto": config.MENSAJE_RESPUESTA_AUTOMATICA,
            }
        ],
        "ultima_ruta_residentes": "",
        "ruta_plantilla_moroso": "",
        "nombre_conjunto": config.NOMBRE_CONJUNTO,
        "correo_gmail": "",
        "ruta_logo": "",
        # Monto de administración que se aplica a todos los residentes de
        # una sola vez desde la pestaña Plantilla / Administración.
        "monto_administracion_general": "",
        # Rango de mora (monto a partir del cual un residente se marca
        # como "Moroso" automáticamente).
        "rango_mora": config.RANGO_MORA_DEFECTO,
    }


def cargar_configuracion() -> dict:
    """Carga la configuración local; si no existe el archivo (primera vez
    que se abre el programa), devuelve los valores por defecto."""
    ruta = _ruta_archivo_config()
    if not ruta.exists():
        return _configuracion_por_defecto()

    try:
        with open(ruta, "r", encoding="utf-8") as f:
            datos = json.load(f)
    except (OSError, json.JSONDecodeError):
        return _configuracion_por_defecto()

    # Compatibilidad: si falta alguna clave (por ejemplo, viene de una
    # versión anterior del programa), se completa con el valor por defecto.
    base = _configuracion_por_defecto()
    base.update(datos or {})
    if not base.get("mensajes_guardados"):
        base["mensajes_guardados"] = _configuracion_por_defecto()["mensajes_guardados"]
    return base


def guardar_configuracion(datos: dict):
    """Guarda el diccionario de configuración local completo en disco."""
    ruta = _ruta_archivo_config()
    try:
        with open(ruta, "w", encoding="utf-8") as f:
            json.dump(datos, f, ensure_ascii=False, indent=2)
    except OSError as e:
        raise ErrorAlmacenamiento(f"No se pudo guardar la configuración local: {e}") from e


# ---------------------------------------------------------------------- #
# Ayudas específicas para las plantillas de mensaje guardadas
# ---------------------------------------------------------------------- #
def obtener_mensajes_guardados() -> list[dict]:
    return cargar_configuracion()["mensajes_guardados"]


def guardar_mensaje(nombre: str, texto: str):
    """Agrega una nueva plantilla de mensaje, o actualiza el texto si ya
    existe una plantilla guardada con ese mismo nombre."""
    if not nombre.strip():
        raise ErrorAlmacenamiento("La plantilla de mensaje necesita un nombre.")

    datos = cargar_configuracion()
    mensajes = datos["mensajes_guardados"]
    for mensaje in mensajes:
        if mensaje["nombre"].strip().lower() == nombre.strip().lower():
            mensaje["texto"] = texto
            break
    else:
        mensajes.append({"nombre": nombre.strip(), "texto": texto})

    guardar_configuracion(datos)


def eliminar_mensaje(nombre: str):
    """Elimina una plantilla de mensaje guardada por nombre."""
    datos = cargar_configuracion()
    mensajes = datos["mensajes_guardados"]
    nuevos = [m for m in mensajes if m["nombre"].strip().lower() != nombre.strip().lower()]
    if len(nuevos) == len(mensajes):
        raise ErrorAlmacenamiento(f"No se encontró la plantilla '{nombre}'.")
    if not nuevos:
        raise ErrorAlmacenamiento("Debe quedar al menos una plantilla de mensaje guardada.")
    datos["mensajes_guardados"] = nuevos
    guardar_configuracion(datos)


def actualizar_valor(clave: str, valor):
    """Actualiza un único valor simple de la configuración (por ejemplo,
    'ruta_plantilla_moroso' o 'nombre_conjunto') y lo guarda en disco."""
    datos = cargar_configuracion()
    datos[clave] = valor
    guardar_configuracion(datos)


# ---------------------------------------------------------------------- #
# Ayudas específicas para el logo del conjunto (no es un dato sensible,
# solo se guarda la ruta del archivo dentro de la carpeta del programa)
# ---------------------------------------------------------------------- #
def obtener_ruta_logo() -> str:
    return cargar_configuracion().get("ruta_logo", "")


def guardar_ruta_logo(ruta: str):
    actualizar_valor("ruta_logo", ruta)

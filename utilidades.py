"""
Funciones de utilidad compartidas por varios módulos, para no repetir
lógica (por ejemplo, el formato de moneda se usa tanto en la carta de
moroso en Word como en los mensajes de WhatsApp).
"""

from urllib.parse import quote

# Indicativo de país que se antepone a los números de WhatsApp de 10
# dígitos (celulares colombianos) que la administradora ingrese sin
# indicativo. Si el número ya trae indicativo (11 dígitos o más), se
# respeta tal cual.
INDICATIVO_PAIS_DEFECTO = "57"


def formatear_monto(monto: str) -> str:
    """Da formato de moneda simple a un monto en texto (ej: '250000' -> '$250.000').
    Si el valor ya viene con formato (por ejemplo '$250.000'), se respeta tal cual."""
    texto = (monto or "").strip()
    if not texto:
        return "$0"
    limpio = texto.replace("$", "").replace(",", "").replace(".", "")
    if limpio.isdigit():
        return f"${int(limpio):,}".replace(",", ".")
    return texto if texto.startswith("$") else f"${texto}"


def limpiar_numero_whatsapp(numero: str) -> str:
    """Deja solo los dígitos de un número de WhatsApp (quita espacios,
    '+', '-', paréntesis, etc.). Si el número quedó con 10 dígitos (un
    celular colombiano sin indicativo), le antepone el indicativo de país
    por defecto, ya que WhatsApp requiere el número completo con
    indicativo para armar el enlace de chat."""
    digitos = "".join(c for c in (numero or "") if c.isdigit())
    if len(digitos) == 10:
        digitos = INDICATIVO_PAIS_DEFECTO + digitos
    return digitos


def url_whatsapp(numero: str, mensaje: str) -> str | None:
    """Arma el enlace de WhatsApp (wa.me) para abrir un chat con un
    mensaje precargado. Devuelve None si el número quedó vacío o no
    parece un número de WhatsApp válido (muy corto)."""
    numero_limpio = limpiar_numero_whatsapp(numero)
    if len(numero_limpio) < 10:
        return None
    return f"https://wa.me/{numero_limpio}?text={quote(mensaje)}"


def recortar_texto(texto: str, longitud: int = 100) -> str:
    """Recorta un texto largo a una sola línea corta, para mostrar un
    adelanto (por ejemplo, el inicio del cuerpo de un correo en la lista)."""
    plano = " ".join((texto or "").split())
    if len(plano) <= longitud:
        return plano
    return plano[:longitud].rstrip() + "…"

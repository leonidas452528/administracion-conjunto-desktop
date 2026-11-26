"""
Módulo para administrar los datos de los residentes que se muestran en el
grid: apto, propietario, identificación, correo y saldo (columnas que
vienen de la plantilla de Excel que usa la administradora), más el estado
(al día / moroso) calculado a partir del saldo, y dos campos opcionales
que no vienen en esa plantilla (WhatsApp y monto de administración) para
quien quiera seguir usando el envío de cartas por WhatsApp o la cuota
general.

Reglas de negocio importantes:
  - El "Apto" es la clave única de cada residente: no se permite tener dos
    registros para el mismo apartamento (evita datos duplicados).
  - Se guardan y cargan desde un archivo Excel (.xlsx) o CSV (.csv), a
    elección del usuario, usando pandas.
  - El "Estado" (Al día / Moroso) ya NO se elige manualmente: se calcula
    automáticamente comparando "Saldo" contra el "rango de mora" que
    define la administradora (ver `establecer_rango_mora`). El "Saldo" es
    la columna que la administradora actualiza manualmente cada mes desde
    su archivo de cartera.
"""

import os
from dataclasses import dataclass

import pandas as pd

import config

COLUMNAS = [
    "Apto", "Propietario", "Identificacion", "Correo", "Saldo", "Estado",
    "WhatsApp", "Monto Administración",
]

# Columnas que vienen tal cual de la plantilla de Excel de la
# administradora (Apto, Propietario, Identificacion, Correo, Saldo). Las
# demás (Estado, WhatsApp, Monto Administración) son propias del programa.
COLUMNAS_PLANTILLA = ["Apto", "Propietario", "Identificacion", "Correo", "Saldo"]


def _a_numero(valor: str) -> float:
    """Convierte un monto en texto (ej: '$1.000.000', '1,000,000', '') a
    número, devolviendo 0.0 si está vacío o no es un número válido."""
    texto = (valor or "").strip().replace("$", "").replace(",", "").replace(".", "")
    if not texto:
        return 0.0
    try:
        return float(texto)
    except ValueError:
        return 0.0


@dataclass
class DatosResidente:
    """Agrupa los campos del formulario de un residente en un solo objeto,
    en vez de pasar varios parámetros sueltos a agregar()/actualizar()."""
    apto: str
    propietario: str
    identificacion: str = ""
    correo: str = ""
    saldo: str = ""
    whatsapp: str = ""
    monto: str = ""


class ErrorResidentes(Exception):
    """Error de validación o de lectura/escritura de los datos de residentes."""


def _normalizar_apto(apto: str) -> str:
    """Normaliza el número de apto/casa para comparar duplicados sin
    importar espacios extra o mayúsculas/minúsculas (ej: ' 101' == '101')."""
    return (apto or "").strip().upper()


class GestorResidentes:
    """Mantiene en memoria la lista de residentes y permite cargarla/guardarla,
    garantizando que no existan dos residentes con el mismo apto/casa."""

    def __init__(self, rango_mora: float = config.RANGO_MORA_DEFECTO):
        self.residentes: list[dict] = []
        self.ultimos_duplicados_omitidos: list[str] = []
        # Monto a partir del cual (incluido) un residente se marca como
        # "Moroso" automáticamente al comparar su "Saldo".
        self.rango_mora: float = rango_mora

    # ------------------------------------------------------------------ #
    # Rango de mora y cálculo automático del estado
    # ------------------------------------------------------------------ #
    def establecer_rango_mora(self, rango_mora: float):
        """Actualiza el rango de mora y recalcula el estado de todos los
        residentes ya cargados con el nuevo valor."""
        self.rango_mora = rango_mora
        self.recalcular_estados()

    def _estado_calculado(self, saldo: str) -> str:
        if self.rango_mora and _a_numero(saldo) >= self.rango_mora:
            return config.ESTADO_MOROSO
        return config.ESTADO_AL_DIA

    def recalcular_estados(self):
        """Vuelve a calcular el campo 'Estado' de cada residente en
        memoria según su 'Saldo' contra el rango de mora actual."""
        for residente in self.residentes:
            residente["Estado"] = self._estado_calculado(residente.get("Saldo", ""))

    # ------------------------------------------------------------------ #
    # Carga y guardado en archivo
    # ------------------------------------------------------------------ #
    def cargar(self, ruta_archivo: str) -> list[dict]:
        """Carga los residentes desde un archivo .xlsx o .csv existente.

        Acepta tanto un archivo con las 5 columnas de la plantilla de la
        administradora (Apto, Propietario, Identificacion, Correo, Saldo)
        como uno que ya incluya las columnas propias del programa
        (Estado, WhatsApp, Monto Administración); las que falten se
        completan vacías.

        Si el archivo trae apartamentos repetidos, se conserva solo el
        primer registro de cada uno y se informan los que se omitieron
        (disponibles en `self.ultimos_duplicados_omitidos`).
        """
        if not os.path.exists(ruta_archivo):
            raise ErrorResidentes(f"No se encontró el archivo: {ruta_archivo}")

        try:
            if ruta_archivo.lower().endswith(".csv"):
                df = pd.read_csv(ruta_archivo, dtype=str).fillna("")
            else:
                df = pd.read_excel(ruta_archivo, dtype=str).fillna("")
        except Exception as e:
            raise ErrorResidentes(f"No se pudo leer el archivo: {e}") from e

        # Aseguramos que existan todas las columnas esperadas (compatibilidad
        # con archivos generados por versiones anteriores del programa, o
        # con el Excel de 5 columnas tal cual lo entrega la administradora).
        for columna in COLUMNAS:
            if columna not in df.columns:
                df[columna] = config.ESTADO_AL_DIA if columna == "Estado" else ""

        df = df[COLUMNAS]

        residentes_unicos: list[dict] = []
        apartamentos_vistos: set[str] = set()
        duplicados_omitidos: list[str] = []

        for registro in df.to_dict(orient="records"):
            clave = _normalizar_apto(registro["Apto"])
            if not clave:
                continue  # fila vacía o sin apto, se ignora
            if clave in apartamentos_vistos:
                duplicados_omitidos.append(f"{registro['Apto']} - {registro['Propietario']}")
                continue
            apartamentos_vistos.add(clave)
            residentes_unicos.append(registro)

        self.residentes = residentes_unicos
        self.ultimos_duplicados_omitidos = duplicados_omitidos
        # El estado siempre se recalcula al cargar: nunca se toma tal
        # cual venía en el archivo, para que quede consistente con el
        # rango de mora vigente.
        self.recalcular_estados()
        return self.residentes

    def guardar(self, ruta_archivo: str):
        """Guarda la lista actual de residentes en un archivo .xlsx o .csv."""
        try:
            df = pd.DataFrame(self.residentes, columns=COLUMNAS)
            if ruta_archivo.lower().endswith(".csv"):
                df.to_csv(ruta_archivo, index=False, encoding="utf-8-sig")
            else:
                df.to_excel(ruta_archivo, index=False)
        except Exception as e:
            raise ErrorResidentes(f"No se pudo guardar el archivo: {e}") from e

    # ------------------------------------------------------------------ #
    # Alta / edición / baja, con validación de duplicados
    # ------------------------------------------------------------------ #
    def existe_apto(self, apto: str, indice_a_excluir: int = None) -> bool:
        """Indica si ya hay un residente registrado con ese apto/casa,
        excluyendo opcionalmente el índice que se está editando."""
        clave = _normalizar_apto(apto)
        for i, residente in enumerate(self.residentes):
            if i == indice_a_excluir:
                continue
            if _normalizar_apto(residente["Apto"]) == clave:
                return True
        return False

    def agregar(self, datos: DatosResidente):
        self._validar_campos(datos.apto, datos.propietario, datos.saldo, datos.monto)
        if self.existe_apto(datos.apto):
            raise ErrorResidentes(
                f"Ya existe un residente registrado en el apto/casa '{datos.apto.strip()}'. "
                "Selecciónalo en el grid y usa 'Actualizar' en lugar de agregarlo de nuevo."
            )
        self.residentes.append(self._registro_desde_datos(datos))

    def actualizar(self, indice: int, datos: DatosResidente):
        self._validar_campos(datos.apto, datos.propietario, datos.saldo, datos.monto)
        if indice < 0 or indice >= len(self.residentes):
            raise ErrorResidentes("Registro no válido para actualizar.")
        if self.existe_apto(datos.apto, indice_a_excluir=indice):
            raise ErrorResidentes(
                f"Ya existe otro residente registrado en el apto/casa '{datos.apto.strip()}'."
            )
        self.residentes[indice] = self._registro_desde_datos(datos)

    def _registro_desde_datos(self, datos: DatosResidente) -> dict:
        saldo = datos.saldo.strip()
        return {
            "Apto": datos.apto.strip(),
            "Propietario": datos.propietario.strip(),
            "Identificacion": datos.identificacion.strip(),
            "Correo": datos.correo.strip(),
            "Saldo": saldo,
            "Estado": self._estado_calculado(saldo),
            "WhatsApp": datos.whatsapp.strip(),
            "Monto Administración": datos.monto.strip(),
        }

    def aplicar_monto_administracion_a_todos(self, monto: str):
        """Asigna el mismo 'Monto Administración' (campo opcional) a todos
        los residentes cargados en memoria (no toca 'Saldo' ni el estado)."""
        monto = monto.strip()
        valor_limpio = monto.replace("$", "").replace(",", "")
        try:
            float(valor_limpio)
        except ValueError as e:
            raise ErrorResidentes("El monto de administración debe ser un número (ej: 250000).") from e
        for residente in self.residentes:
            residente["Monto Administración"] = monto

    def eliminar(self, indice: int):
        if indice < 0 or indice >= len(self.residentes):
            raise ErrorResidentes("Registro no válido para eliminar.")
        del self.residentes[indice]

    @staticmethod
    def _validar_campos(apto: str, propietario: str, saldo: str = "", monto: str = ""):
        if not apto.strip() or not propietario.strip():
            raise ErrorResidentes("El apartamento/casa y el propietario son obligatorios.")
        for etiqueta, valor in (("El saldo", saldo),
                                 ("El monto de administración", monto)):
            if valor.strip():
                valor_limpio = valor.strip().replace("$", "").replace(",", "")
                try:
                    float(valor_limpio)
                except ValueError as e:
                    raise ErrorResidentes(
                        f"{etiqueta} debe ser un número (ej: 250000)."
                    ) from e

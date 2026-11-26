"""
Administración de Conjunto Residencial - Interfaz de escritorio (PySide6)

Funcionalidades:
  1. Configuración de la cuenta de Gmail (credenciales guardables de forma
     permanente y cifrada, usada para enviar las cartas de moroso por
     correo), el nombre del conjunto y su logo.
  2. Grid de residentes (apto, propietario, identificación, correo y
     saldo) sin datos duplicados, con generación de cartas de moroso en
     Word (con el logo del conjunto) a partir de una plantilla editable,
     enviables por correo o por WhatsApp.

Ejecutar con:  python main.py
"""

import os
import shutil
import sys
import webbrowser

from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QDesktopServices, QPixmap
from PySide6.QtWidgets import (
    QAbstractItemView, QApplication, QComboBox, QFileDialog, QFormLayout,
    QFrame, QGroupBox, QHBoxLayout, QHeaderView, QLabel,
    QLineEdit, QMainWindow, QMessageBox,
    QPushButton, QScrollArea, QTableWidget, QTableWidgetItem,
    QTabWidget, QVBoxLayout, QWidget,
)

import almacenamiento
import config
from carta_moroso import (
    ErrorCartaMoroso, crear_plantilla_default, generar_carta_moroso_pdf,
    generar_listado_morosos_word,
)
from email_utils import ClienteCorreo, ErrorCorreo
from estilos import HOJA_DE_ESTILOS, marcar_boton_peligro, marcar_boton_secundario
from hilos import TareaEnHilo
from residentes import COLUMNAS as COLUMNAS_RESIDENTES
from residentes import DatosResidente, ErrorResidentes, GestorResidentes
from utilidades import formatear_monto, url_whatsapp

EXTENSIONES_LOGO_VALIDAS = (".png", ".jpg", ".jpeg")

# Ancho inicial (en píxeles) de cada columna del grid de residentes, en el
# mismo orden que COLUMNAS_RESIDENTES. Son solo el punto de partida: el
# usuario puede arrastrar los bordes para ajustarlos, y si la suma no cabe
# en el ancho de la ventana aparece la barra de scroll horizontal de la
# tabla en vez de apretar el texto.
ANCHOS_COLUMNAS_RESIDENTES = [70, 220, 130, 220, 110, 90, 110, 160]


class VentanaPrincipal(QMainWindow):
    """Ventana principal de la aplicación, con las pestañas del programa."""

    def __init__(self):
        super().__init__()
        self.setWindowTitle("Administración de Conjunto Residencial")
        self.resize(1150, 760)

        # --- Estado compartido de la aplicación ---
        self.cliente_correo: ClienteCorreo | None = None
        self.indice_residente_seleccionado: int | None = None
        # Mapa entre la fila visible del grid (que puede estar filtrado por
        # "Mostrar: Solo morosos" / "Solo al día") y el índice real del
        # residente en self.gestor_residentes.residentes.
        self.indices_filtrados: list[int] = []
        self._hilos_activos: list[TareaEnHilo] = []

        self.config_local = almacenamiento.cargar_configuracion()
        self.correo_gmail_guardado, self.password_gmail_guardada = almacenamiento.obtener_credenciales_gmail()
        self.ruta_plantilla_moroso = (
            self.config_local.get("ruta_plantilla_moroso") or config.RUTA_PLANTILLA_MOROSO_DEFECTO
        )
        self.nombre_conjunto = self.config_local.get("nombre_conjunto") or config.NOMBRE_CONJUNTO
        self.ruta_logo = almacenamiento.obtener_ruta_logo()
        self.ruta_archivo_residentes = (
            self.config_local.get("ultima_ruta_residentes")
            or os.path.abspath(config.ARCHIVO_RESIDENTES_DEFECTO)
        )
        try:
            self.rango_mora = float(self.config_local.get("rango_mora") or config.RANGO_MORA_DEFECTO)
        except (TypeError, ValueError):
            self.rango_mora = config.RANGO_MORA_DEFECTO
        self.monto_administracion_general = self.config_local.get("monto_administracion_general") or ""
        self.gestor_residentes = GestorResidentes(rango_mora=self.rango_mora)

        self._construir_interfaz()

    # ------------------------------------------------------------------ #
    # Utilidad para ejecutar tareas de red sin congelar la interfaz
    # ------------------------------------------------------------------ #
    def _ejecutar_en_hilo(self, funcion, slot_resultado=None, slot_error=None):
        """Ejecuta `funcion` (sin argumentos: la lógica de cada acción se
        arma como un closure `tarea()` que ya captura lo que necesita) en
        un hilo aparte, y conecta los resultados/errores a los callbacks
        indicados sin congelar la interfaz."""
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        hilo = TareaEnHilo(funcion)

        def _finalizar():
            QApplication.restoreOverrideCursor()
            if hilo in self._hilos_activos:
                self._hilos_activos.remove(hilo)

        if slot_resultado:
            hilo.resultado.connect(slot_resultado)
        hilo.resultado.connect(_finalizar)

        if slot_error:
            hilo.error.connect(slot_error)
        else:
            hilo.error.connect(lambda msg: QMessageBox.critical(self, "Error", msg))
        hilo.error.connect(_finalizar)

        self._hilos_activos.append(hilo)
        hilo.start()

    @staticmethod
    def _filas_seleccionadas(vista) -> list[int]:
        return sorted({indice.row() for indice in vista.selectedIndexes()})

    @staticmethod
    def _etiqueta_info(texto: str) -> QLabel:
        """QLabel de texto explicativo largo, con ajuste de línea activado
        para que no fuerce el ancho de toda la pestaña (antes obligaba a
        un scroll horizontal solo para leer una frase de ayuda)."""
        etiqueta = QLabel(texto)
        etiqueta.setWordWrap(True)
        return etiqueta

    @staticmethod
    def _elidir_texto_label(label: QLabel, texto: str):
        """Muestra `texto` en `label` recortado con '...' si no cabe en su
        ancho máximo, para que una ruta de archivo larga no fuerce el
        ancho de toda la pestaña (el texto completo queda en el tooltip)."""
        metricas = label.fontMetrics()
        ancho_disponible = label.maximumWidth() or label.width() or 320
        label.setText(metricas.elidedText(texto, Qt.TextElideMode.ElideMiddle, ancho_disponible))

    @staticmethod
    def _envolver_en_scroll(contenido: QWidget) -> QScrollArea:
        """Envuelve el contenido de una pestaña en un QScrollArea, para que
        si la ventana queda más chica que el contenido (por resolución de
        pantalla, o por tener muchos residentes cargados en la tabla)
        aparezca una barra de desplazamiento en vez de que todo se vea
        apretado o cortado."""
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setWidget(contenido)
        return scroll

    # ------------------------------------------------------------------ #
    # Construcción general de la interfaz
    # ------------------------------------------------------------------ #
    def _construir_interfaz(self):
        contenedor = QWidget()
        layout_general = QVBoxLayout(contenedor)
        layout_general.setContentsMargins(0, 0, 0, 0)
        layout_general.setSpacing(0)

        layout_general.addWidget(self._crear_banner_encabezado())

        pestanas = QTabWidget()
        layout_general.addWidget(pestanas, stretch=1)

        pestanas.addTab(self._crear_tab_configuracion(), "Configuración")
        pestanas.addTab(self._crear_tab_plantilla(), "Plantilla / Administración")

        self.setCentralWidget(contenedor)
        self.statusBar().showMessage("Listo")

    def _crear_banner_encabezado(self) -> QWidget:
        """Barra superior con el logo y el nombre del conjunto, visible en
        las tres pestañas, para darle identidad a la aplicación."""
        banner = QFrame()
        banner.setObjectName("bannerEncabezado")
        layout = QHBoxLayout(banner)
        layout.setContentsMargins(20, 14, 20, 14)
        layout.setSpacing(14)

        self.lbl_logo_encabezado = QLabel()
        self.lbl_logo_encabezado.setFixedSize(48, 48)
        self.lbl_logo_encabezado.setScaledContents(False)
        self.lbl_logo_encabezado.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.lbl_logo_encabezado)

        columna_textos = QVBoxLayout()
        columna_textos.setSpacing(0)
        self.lbl_titulo_encabezado = QLabel(self.nombre_conjunto)
        self.lbl_titulo_encabezado.setObjectName("tituloEncabezado")
        self.lbl_subtitulo_encabezado = QLabel("Sistema de administración")
        self.lbl_subtitulo_encabezado.setObjectName("subtituloEncabezado")
        columna_textos.addWidget(self.lbl_titulo_encabezado)
        columna_textos.addWidget(self.lbl_subtitulo_encabezado)
        layout.addLayout(columna_textos)
        layout.addStretch()

        self._actualizar_logo_encabezado()
        return banner

    def _actualizar_logo_encabezado(self):
        pixmap = self._cargar_pixmap_logo(48, 48)
        if pixmap:
            self.lbl_logo_encabezado.setPixmap(pixmap)
            self.lbl_logo_encabezado.setText("")
        else:
            self.lbl_logo_encabezado.setPixmap(QPixmap())
            self.lbl_logo_encabezado.setText("🏠")
            self.lbl_logo_encabezado.setStyleSheet("font-size: 22pt;")

    def _cargar_pixmap_logo(self, ancho: int, alto: int) -> QPixmap | None:
        if not self.ruta_logo or not os.path.exists(self.ruta_logo):
            return None
        pixmap = QPixmap(self.ruta_logo)
        if pixmap.isNull():
            return None
        return pixmap.scaled(
            ancho, alto, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation
        )

    # ------------------------------------------------------------------ #
    # TAB 1: Configuración
    # ------------------------------------------------------------------ #
    def _crear_tab_configuracion(self) -> QWidget:
        widget = QWidget()
        layout = QVBoxLayout(widget)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(18)

        layout.addWidget(self._crear_grupo_gmail())
        layout.addWidget(self._crear_grupo_conjunto())
        layout.addStretch()
        return self._envolver_en_scroll(widget)

    def _crear_grupo_gmail(self) -> QWidget:
        grupo = QGroupBox("Conexión con Gmail")
        layout = QVBoxLayout(grupo)

        formulario = QFormLayout()
        self.txt_correo = QLineEdit(self.correo_gmail_guardado)
        self.txt_password = QLineEdit(self.password_gmail_guardada)
        self.txt_password.setEchoMode(QLineEdit.EchoMode.Password)
        formulario.addRow("Correo Gmail:", self.txt_correo)
        formulario.addRow("Contraseña de aplicación:", self.txt_password)
        layout.addLayout(formulario)

        layout.addWidget(self._etiqueta_info(
            "No es la contraseña normal de Gmail. Se genera en:\n"
            "https://myaccount.google.com/apppasswords "
            "(requiere verificación en 2 pasos activada)."
        ))

        fila_botones_gmail = QHBoxLayout()
        btn_conectar = QPushButton("Conectar")
        btn_conectar.clicked.connect(self.accion_conectar)
        btn_guardar_credenciales = QPushButton("Guardar credenciales (permanente)")
        btn_guardar_credenciales.clicked.connect(self.accion_guardar_credenciales_gmail)
        btn_eliminar_credenciales = QPushButton("Eliminar credenciales guardadas")
        marcar_boton_peligro(btn_eliminar_credenciales)
        btn_eliminar_credenciales.clicked.connect(self.accion_eliminar_credenciales_gmail)
        fila_botones_gmail.addWidget(btn_conectar)
        fila_botones_gmail.addWidget(btn_guardar_credenciales)
        fila_botones_gmail.addWidget(btn_eliminar_credenciales)
        fila_botones_gmail.addStretch()
        layout.addLayout(fila_botones_gmail)

        self.lbl_estado_conexion = QLabel("No conectado")
        layout.addWidget(self.lbl_estado_conexion)

        layout.addWidget(self._etiqueta_info(
            "La contraseña se guarda cifrada en el almacén de credenciales del sistema "
            "operativo (no en un archivo de texto plano) solo cuando presionas "
            "'Guardar credenciales'; si no lo haces, se pide de nuevo cada vez que abres "
            "el programa."
        ))
        return grupo

    def _crear_grupo_conjunto(self) -> QWidget:
        grupo = QGroupBox("Datos del conjunto residencial")
        layout = QVBoxLayout(grupo)

        formulario = QFormLayout()
        self.txt_nombre_conjunto = QLineEdit(self.nombre_conjunto)
        formulario.addRow("Nombre del conjunto:", self.txt_nombre_conjunto)
        layout.addLayout(formulario)

        btn_guardar_nombre = QPushButton("Guardar nombre del conjunto")
        btn_guardar_nombre.clicked.connect(self.accion_guardar_nombre_conjunto)
        layout.addWidget(btn_guardar_nombre, alignment=Qt.AlignmentFlag.AlignLeft)

        layout.addSpacing(10)
        fila_logo = QHBoxLayout()

        self.lbl_vista_previa_logo = QLabel()
        self.lbl_vista_previa_logo.setObjectName("marcoLogo")
        self.lbl_vista_previa_logo.setFixedSize(
            config.ANCHO_LOGO_VISTA_PREVIA, config.ALTO_LOGO_VISTA_PREVIA
        )
        self.lbl_vista_previa_logo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        fila_logo.addWidget(self.lbl_vista_previa_logo)

        columna_botones_logo = QVBoxLayout()
        btn_cargar_logo = QPushButton("Cargar logo (PNG)")
        btn_cargar_logo.clicked.connect(self.accion_cargar_logo)
        btn_quitar_logo = QPushButton("Quitar logo")
        marcar_boton_secundario(btn_quitar_logo)
        btn_quitar_logo.clicked.connect(self.accion_quitar_logo)
        columna_botones_logo.addWidget(btn_cargar_logo)
        columna_botones_logo.addWidget(btn_quitar_logo)
        columna_botones_logo.addWidget(self._etiqueta_info(
            "El logo aparece en la parte superior del programa y se incluye\n"
            "automáticamente en el PDF de estado de cuenta y en la carta de\n"
            "moroso (en la plantilla de Word, para que se pueda reubicar)."
        ))
        columna_botones_logo.addStretch()
        fila_logo.addLayout(columna_botones_logo)
        fila_logo.addStretch()
        layout.addLayout(fila_logo)

        self._actualizar_vista_previa_logo()
        return grupo

    def _actualizar_vista_previa_logo(self):
        pixmap = self._cargar_pixmap_logo(
            config.ANCHO_LOGO_VISTA_PREVIA - 16, config.ALTO_LOGO_VISTA_PREVIA - 16
        )
        if pixmap:
            self.lbl_vista_previa_logo.setPixmap(pixmap)
            self.lbl_vista_previa_logo.setText("")
        else:
            self.lbl_vista_previa_logo.setPixmap(QPixmap())
            self.lbl_vista_previa_logo.setText("Sin logo")

    def accion_conectar(self):
        correo = self.txt_correo.text().strip()
        password = self.txt_password.text().strip()
        if not correo or not password:
            QMessageBox.warning(self, "Datos incompletos", "Ingresa el correo y la contraseña de aplicación.")
            return

        self.lbl_estado_conexion.setText("Conectando...")

        def tarea():
            cliente = ClienteCorreo(correo, password)
            cliente.verificar_conexion()
            return cliente

        def al_conectar(cliente):
            self.cliente_correo = cliente
            self.lbl_estado_conexion.setText(f"Conectado como {correo}")
            QMessageBox.information(self, "Conexión exitosa", "Cuenta conectada correctamente.")

        def al_fallar(mensaje):
            self.lbl_estado_conexion.setText("No conectado")
            QMessageBox.critical(self, "Error de conexión", mensaje)

        self._ejecutar_en_hilo(tarea, al_conectar, al_fallar)

    def accion_guardar_credenciales_gmail(self):
        correo = self.txt_correo.text().strip()
        password = self.txt_password.text().strip()
        if not correo or not password:
            QMessageBox.warning(
                self, "Datos incompletos",
                "Ingresa el correo y la contraseña de aplicación antes de guardarlos."
            )
            return
        try:
            almacenamiento.guardar_credenciales_gmail(correo, password)
        except almacenamiento.ErrorAlmacenamiento as e:
            QMessageBox.critical(self, "No se pudo guardar", str(e))
            return
        self.correo_gmail_guardado = correo
        self.password_gmail_guardada = password
        QMessageBox.information(
            self, "Guardadas",
            "El correo y la contraseña quedaron guardados de forma permanente. La "
            "próxima vez que abras el programa ya estarán prellenados y solo tendrás "
            "que presionar 'Conectar'."
        )

    def accion_eliminar_credenciales_gmail(self):
        almacenamiento.eliminar_credenciales_gmail()
        self.txt_correo.clear()
        self.txt_password.clear()
        self.correo_gmail_guardado = ""
        self.password_gmail_guardada = ""
        QMessageBox.information(
            self, "Eliminadas", "Se eliminaron las credenciales de Gmail guardadas en este computador."
        )

    def accion_guardar_nombre_conjunto(self):
        nombre = self.txt_nombre_conjunto.text().strip() or config.NOMBRE_CONJUNTO
        self.nombre_conjunto = nombre
        almacenamiento.actualizar_valor("nombre_conjunto", nombre)
        self.lbl_titulo_encabezado.setText(nombre)
        QMessageBox.information(self, "Guardado", "Se guardó el nombre del conjunto residencial.")

    def accion_cargar_logo(self):
        ruta_origen, _ = QFileDialog.getOpenFileName(
            self, "Elegir logo del conjunto", "", "Imágenes (*.png *.jpg *.jpeg)"
        )
        if not ruta_origen:
            return
        extension = os.path.splitext(ruta_origen)[1].lower()
        if extension not in EXTENSIONES_LOGO_VALIDAS:
            QMessageBox.warning(self, "Formato no válido", "Elige un archivo PNG o JPG.")
            return

        try:
            os.makedirs(config.CARPETA_LOGO, exist_ok=True)
            ruta_destino = os.path.join(config.CARPETA_LOGO, f"logo{extension}")
            shutil.copyfile(ruta_origen, ruta_destino)
        except OSError as e:
            QMessageBox.critical(self, "Error", f"No se pudo copiar el logo: {e}")
            return

        self.ruta_logo = ruta_destino
        almacenamiento.guardar_ruta_logo(ruta_destino)
        self._actualizar_vista_previa_logo()
        self._actualizar_logo_encabezado()
        QMessageBox.information(
            self, "Logo cargado",
            "El logo quedó guardado. Para incluirlo también en la carta de moroso, usa el "
            "botón 'Regenerar plantilla con el logo actual' en la pestaña "
            "Plantilla / Administración."
        )

    def accion_quitar_logo(self):
        self.ruta_logo = ""
        almacenamiento.guardar_ruta_logo("")
        self._actualizar_vista_previa_logo()
        self._actualizar_logo_encabezado()

    # ------------------------------------------------------------------ #
    # TAB 2: Plantilla / Administración (grid de residentes)
    # ------------------------------------------------------------------ #
    def _crear_grupo_monto_general(self) -> QWidget:
        grupo = QGroupBox("Monto de administración general")
        layout = QVBoxLayout(grupo)
        layout.addWidget(self._etiqueta_info(
            "Define un único valor de cuota de administración y aplícalo de "
            "una sola vez a todos los residentes del grid."
        ))
        fila = QHBoxLayout()
        self.txt_monto_general = QLineEdit(self.monto_administracion_general)
        self.txt_monto_general.setPlaceholderText("Ej: 250000")
        btn_aplicar_monto = QPushButton("Aplicar a todos los residentes")
        btn_aplicar_monto.clicked.connect(self.accion_aplicar_monto_general)
        fila.addWidget(self.txt_monto_general, stretch=1)
        fila.addWidget(btn_aplicar_monto)
        layout.addLayout(fila)
        return grupo

    def _crear_grupo_rango_mora(self) -> QWidget:
        grupo = QGroupBox("Rango de mora")
        layout = QVBoxLayout(grupo)
        layout.addWidget(self._etiqueta_info(
            "Monto a partir del cual (incluido) un residente pasa "
            "automáticamente a estado \"Moroso\" (ej: 1.000.000)."
        ))
        fila = QHBoxLayout()
        self.txt_rango_mora = QLineEdit(str(int(self.rango_mora)) if self.rango_mora else "")
        self.txt_rango_mora.setPlaceholderText("Ej: 1000000")
        btn_guardar_rango = QPushButton("Guardar rango")
        btn_guardar_rango.clicked.connect(self.accion_guardar_rango_mora)
        fila.addWidget(self.txt_rango_mora, stretch=1)
        fila.addWidget(btn_guardar_rango)
        layout.addLayout(fila)
        return grupo

    def accion_aplicar_monto_general(self):
        monto = self.txt_monto_general.text().strip()
        if not monto:
            QMessageBox.warning(self, "Falta el monto", "Ingresa el monto de administración a aplicar.")
            return
        if not self.gestor_residentes.residentes:
            QMessageBox.warning(self, "Sin residentes", "No hay residentes cargados en el grid.")
            return
        try:
            self.gestor_residentes.aplicar_monto_administracion_a_todos(monto)
        except ErrorResidentes as e:
            QMessageBox.critical(self, "Dato inválido", str(e))
            return
        self.monto_administracion_general = monto
        almacenamiento.actualizar_valor("monto_administracion_general", monto)
        self.txt_monto.setText(monto)
        self._refrescar_tabla_residentes()
        QMessageBox.information(
            self, "Aplicado",
            f"Se asignó {formatear_monto(monto)} como monto de administración a los "
            f"{len(self.gestor_residentes.residentes)} residentes del grid.\n\n"
            "No olvides presionar 'Guardar' para que quede en el archivo."
        )

    def accion_guardar_rango_mora(self):
        texto = self.txt_rango_mora.text().strip()
        valor_limpio = texto.replace("$", "").replace(",", "").replace(".", "")
        try:
            rango = float(valor_limpio) if valor_limpio else 0.0
        except ValueError:
            QMessageBox.critical(self, "Dato inválido", "El rango de mora debe ser un número (ej: 1000000).")
            return
        self.rango_mora = rango
        self.gestor_residentes.establecer_rango_mora(rango)
        almacenamiento.actualizar_valor("rango_mora", rango)
        self._refrescar_tabla_residentes()
        QMessageBox.information(
            self, "Rango guardado",
            # ¡Ojo! formatear_monto() interpreta el "." como separador de
            # miles (formato "1.000.000"), así que hay que pasarle un
            # entero sin parte decimal (str(int(rango))), no str(rango):
            # str(1.0) da "1.0" y formatear_monto lo leería como "10".
            f"El rango de mora quedó en {formatear_monto(str(int(rango)))}. Los estados del "
            "grid ya se recalcularon; presiona 'Guardar' para que quede en el archivo."
        )

    def _crear_tab_plantilla(self) -> QWidget:
        widget = QWidget()
        layout = QVBoxLayout(widget)
        layout.setContentsMargins(14, 14, 14, 14)

        barra_archivo = QHBoxLayout()
        btn_abrir = QPushButton("Abrir archivo...")
        btn_abrir.clicked.connect(self.accion_abrir_archivo_residentes)
        btn_guardar = QPushButton("Guardar")
        btn_guardar.clicked.connect(self.accion_guardar_residentes)
        btn_guardar_como = QPushButton("Guardar como...")
        marcar_boton_secundario(btn_guardar_como)
        btn_guardar_como.clicked.connect(self.accion_guardar_como_residentes)
        self.lbl_ruta_residentes = QLabel(self.ruta_archivo_residentes)
        self.lbl_ruta_residentes.setProperty("rol", "meta")
        # Una ruta de archivo larga no debe forzar el ancho de toda la
        # pestaña (eso obligaba a un scroll horizontal molesto): se ajusta
        # con "..." al final y se puede ver completa en el tooltip.
        self.lbl_ruta_residentes.setMaximumWidth(320)
        self.lbl_ruta_residentes.setToolTip(self.ruta_archivo_residentes)
        self._elidir_texto_label(self.lbl_ruta_residentes, self.ruta_archivo_residentes)
        barra_archivo.addWidget(btn_abrir)
        barra_archivo.addWidget(btn_guardar)
        barra_archivo.addWidget(btn_guardar_como)
        barra_archivo.addWidget(self.lbl_ruta_residentes)
        barra_archivo.addStretch()
        layout.addLayout(barra_archivo)

        grupo_form = QGroupBox("Datos del residente")
        form_layout = QFormLayout(grupo_form)
        self.txt_apto = QLineEdit()
        self.txt_propietario = QLineEdit()
        self.txt_identificacion = QLineEdit()
        self.txt_correo_residente = QLineEdit()
        self.txt_saldo = QLineEdit()
        self.txt_saldo.setPlaceholderText("Ej: 250000")

        form_layout.addRow("Apto/Casa:", self.txt_apto)
        form_layout.addRow("Propietario:", self.txt_propietario)
        form_layout.addRow("Identificación:", self.txt_identificacion)
        form_layout.addRow("Correo:", self.txt_correo_residente)
        form_layout.addRow("Saldo:", self.txt_saldo)
        form_layout.addRow(self._etiqueta_info(
            "El \"Estado\" (Al día / Moroso) ya no se elige aquí: se calcula "
            "solo, comparando el \"Saldo\" contra el rango de mora "
            "configurado más abajo."
        ))

        linea_opcionales = QFrame()
        linea_opcionales.setFrameShape(QFrame.Shape.HLine)
        form_layout.addRow(linea_opcionales)
        form_layout.addRow(self._etiqueta_info(
            "Campos opcionales (no vienen en la plantilla de Excel de la "
            "administradora; solo se usan si quieres seguir enviando cartas "
            "por WhatsApp o llevar una cuota de administración aparte)."
        ))
        self.txt_whatsapp = QLineEdit()
        self.txt_whatsapp.setPlaceholderText("Ej: 3001234567")
        self.txt_monto = QLineEdit(self.monto_administracion_general)
        form_layout.addRow("WhatsApp:", self.txt_whatsapp)
        form_layout.addRow("Monto administración:", self.txt_monto)

        fila_botones_form = QHBoxLayout()
        btn_agregar = QPushButton("Agregar")
        btn_agregar.clicked.connect(self.accion_agregar_residente)
        btn_actualizar = QPushButton("Actualizar seleccionado")
        marcar_boton_secundario(btn_actualizar)
        btn_actualizar.clicked.connect(self.accion_actualizar_residente)
        btn_eliminar = QPushButton("Eliminar seleccionado")
        marcar_boton_peligro(btn_eliminar)
        btn_eliminar.clicked.connect(self.accion_eliminar_residente)
        btn_limpiar = QPushButton("Limpiar campos")
        marcar_boton_secundario(btn_limpiar)
        btn_limpiar.clicked.connect(self._limpiar_formulario_residente)
        fila_botones_form.addWidget(btn_agregar)
        fila_botones_form.addWidget(btn_actualizar)
        fila_botones_form.addWidget(btn_eliminar)
        fila_botones_form.addWidget(btn_limpiar)
        fila_botones_form.addStretch()
        form_layout.addRow(fila_botones_form)

        layout.addWidget(grupo_form)

        fila_grupos_globales = QHBoxLayout()
        fila_grupos_globales.addWidget(self._crear_grupo_monto_general())
        fila_grupos_globales.addWidget(self._crear_grupo_rango_mora())
        layout.addLayout(fila_grupos_globales)

        fila_filtro_tabla = QHBoxLayout()
        fila_filtro_tabla.addWidget(QLabel("Mostrar:"))
        self.combo_filtro_estado = QComboBox()
        self.combo_filtro_estado.addItems(["Todos", "Solo morosos", "Solo al día"])
        self.combo_filtro_estado.currentIndexChanged.connect(self._on_cambiar_filtro_estado)
        fila_filtro_tabla.addWidget(self.combo_filtro_estado)
        fila_filtro_tabla.addStretch()
        layout.addLayout(fila_filtro_tabla)

        self.tabla_residentes = QTableWidget(0, len(COLUMNAS_RESIDENTES))
        self.tabla_residentes.setHorizontalHeaderLabels(COLUMNAS_RESIDENTES)
        self.tabla_residentes.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
        for columna, ancho in enumerate(ANCHOS_COLUMNAS_RESIDENTES):
            self.tabla_residentes.setColumnWidth(columna, ancho)
        self.tabla_residentes.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.tabla_residentes.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.tabla_residentes.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.tabla_residentes.setAlternatingRowColors(True)
        # Alto mínimo para que siempre se alcancen a ver varias filas (en
        # vez de aplastarse a 1 fila) aunque la ventana quede chica; si aun
        # así no caben todos los residentes, aparece la barra de scroll
        # propia de la tabla.
        self.tabla_residentes.setMinimumHeight(280)
        self.tabla_residentes.itemSelectionChanged.connect(self._on_seleccionar_residente)
        layout.addWidget(self.tabla_residentes)

        grupo_moroso = QGroupBox("Cartas de moroso (Word)")
        layout_moroso = QVBoxLayout(grupo_moroso)

        fila_plantilla_moroso = QHBoxLayout()
        self.lbl_plantilla_moroso = QLabel(self.ruta_plantilla_moroso)
        self.lbl_plantilla_moroso.setProperty("rol", "meta")
        btn_elegir_plantilla = QPushButton("Elegir plantilla de Word...")
        marcar_boton_secundario(btn_elegir_plantilla)
        btn_elegir_plantilla.clicked.connect(self.accion_elegir_plantilla_moroso)
        btn_editar_plantilla = QPushButton("Crear / abrir plantilla en Word")
        marcar_boton_secundario(btn_editar_plantilla)
        btn_editar_plantilla.clicked.connect(self.accion_abrir_plantilla_moroso)
        btn_regenerar_plantilla = QPushButton("Regenerar plantilla con el logo actual")
        marcar_boton_secundario(btn_regenerar_plantilla)
        btn_regenerar_plantilla.clicked.connect(self.accion_regenerar_plantilla_con_logo)
        fila_plantilla_moroso.addWidget(QLabel("Plantilla actual:"))
        fila_plantilla_moroso.addWidget(self.lbl_plantilla_moroso, stretch=1)
        fila_plantilla_moroso.addWidget(btn_elegir_plantilla)
        fila_plantilla_moroso.addWidget(btn_editar_plantilla)
        fila_plantilla_moroso.addWidget(btn_regenerar_plantilla)
        layout_moroso.addLayout(fila_plantilla_moroso)

        fila_botones_moroso = QHBoxLayout()
        btn_generar_carta = QPushButton("Generar carta (seleccionado)")
        btn_generar_carta.clicked.connect(self.accion_generar_carta_moroso)
        btn_enviar_carta = QPushButton("Enviar carta por correo (seleccionado)")
        btn_enviar_carta.clicked.connect(self.accion_enviar_carta_moroso)
        btn_todas_cartas = QPushButton("Generar y enviar a todos los morosos")
        marcar_boton_secundario(btn_todas_cartas)
        btn_todas_cartas.clicked.connect(self.accion_generar_enviar_todas_cartas)
        fila_botones_moroso.addWidget(btn_generar_carta)
        fila_botones_moroso.addWidget(btn_enviar_carta)
        fila_botones_moroso.addWidget(btn_todas_cartas)
        fila_botones_moroso.addStretch()
        layout_moroso.addLayout(fila_botones_moroso)

        fila_listado_moroso = QHBoxLayout()
        btn_listado_word = QPushButton("Generar Word con todos los morosos")
        marcar_boton_secundario(btn_listado_word)
        btn_listado_word.clicked.connect(self.accion_generar_word_todos_morosos)
        fila_listado_moroso.addWidget(btn_listado_word)
        fila_listado_moroso.addStretch()
        layout_moroso.addLayout(fila_listado_moroso)
        layout_moroso.addWidget(self._etiqueta_info(
            "Genera un Word con la lista de todos los morosos (Apto, Propietario "
            "y monto que debe cada uno), para revisarla o imprimirla de un vistazo "
            "sin tener que abrir el grid ni una carta por persona."
        ))

        fila_whatsapp_moroso = QHBoxLayout()
        btn_whatsapp_todos = QPushButton("Enviar carta a todos los morosos por WhatsApp")
        marcar_boton_secundario(btn_whatsapp_todos)
        btn_whatsapp_todos.clicked.connect(self.accion_enviar_whatsapp_todos_morosos)
        fila_whatsapp_moroso.addWidget(btn_whatsapp_todos)
        fila_whatsapp_moroso.addStretch()
        layout_moroso.addLayout(fila_whatsapp_moroso)
        layout_moroso.addWidget(self._etiqueta_info(
            "Genera la carta de cada moroso (para tu registro) y abre una "
            "pestaña de WhatsApp Web por cada uno, con el número de la "
            "columna 'WhatsApp' y el mensaje ya redactado; solo falta "
            "presionar enviar en cada chat (WhatsApp no permite adjuntar el "
            "Word de forma automática, así que si quieres mandar el archivo, "
            "adjúntalo manualmente en el chat que se abre)."
        ))

        layout.addWidget(grupo_moroso)

        if os.path.exists(self.ruta_archivo_residentes):
            self._cargar_residentes_desde(self.ruta_archivo_residentes)

        return self._envolver_en_scroll(widget)

    def _indices_residentes_filtrados(self) -> list[int]:
        """Índices (en self.gestor_residentes.residentes) de los residentes
        que corresponden al filtro elegido en 'Mostrar' (Todos, Solo
        morosos, Solo al día)."""
        residentes = self.gestor_residentes.residentes
        filtro = self.combo_filtro_estado.currentText() if hasattr(self, "combo_filtro_estado") else "Todos"
        if filtro == "Solo morosos":
            return [i for i, r in enumerate(residentes) if r["Estado"] == config.ESTADO_MOROSO]
        if filtro == "Solo al día":
            return [i for i, r in enumerate(residentes) if r["Estado"] == config.ESTADO_AL_DIA]
        return list(range(len(residentes)))

    def _refrescar_tabla_residentes(self):
        self.indices_filtrados = self._indices_residentes_filtrados()
        self.tabla_residentes.setRowCount(len(self.indices_filtrados))
        for fila, indice_real in enumerate(self.indices_filtrados):
            residente = self.gestor_residentes.residentes[indice_real]
            valores = [residente[columna] for columna in COLUMNAS_RESIDENTES]
            for columna, valor in enumerate(valores):
                self.tabla_residentes.setItem(fila, columna, QTableWidgetItem(str(valor)))

    def _on_cambiar_filtro_estado(self, _indice: int):
        self._refrescar_tabla_residentes()
        self._limpiar_formulario_residente()

    def _limpiar_formulario_residente(self):
        self.txt_apto.clear()
        self.txt_propietario.clear()
        self.txt_identificacion.clear()
        self.txt_correo_residente.clear()
        self.txt_saldo.clear()
        self.txt_whatsapp.clear()
        # El monto administración se deja prellenado con el monto general
        # (si hay uno configurado), para agilizar el alta de residentes.
        self.txt_monto.setText(self.monto_administracion_general)
        self.indice_residente_seleccionado = None
        self.tabla_residentes.clearSelection()

    def _on_seleccionar_residente(self):
        filas = self._filas_seleccionadas(self.tabla_residentes)
        if not filas or filas[0] >= len(self.indices_filtrados):
            return
        # La fila visible puede no coincidir con el índice real del
        # residente si hay un filtro aplicado ("Solo morosos" / "Solo al
        # día"): se traduce con el mapa armado en _refrescar_tabla_residentes.
        indice = self.indices_filtrados[filas[0]]
        self.indice_residente_seleccionado = indice
        residente = self.gestor_residentes.residentes[indice]
        self.txt_apto.setText(residente["Apto"])
        self.txt_propietario.setText(residente["Propietario"])
        self.txt_identificacion.setText(residente.get("Identificacion", ""))
        self.txt_correo_residente.setText(residente["Correo"])
        self.txt_saldo.setText(residente["Saldo"])
        self.txt_whatsapp.setText(residente.get("WhatsApp", ""))
        self.txt_monto.setText(residente.get("Monto Administración", ""))

    def _cargar_residentes_desde(self, ruta):
        try:
            self.gestor_residentes.cargar(ruta)
            self.ruta_archivo_residentes = ruta
            self.lbl_ruta_residentes.setToolTip(ruta)
            self._elidir_texto_label(self.lbl_ruta_residentes, ruta)
            almacenamiento.actualizar_valor("ultima_ruta_residentes", ruta)
            self._refrescar_tabla_residentes()
            if self.gestor_residentes.ultimos_duplicados_omitidos:
                QMessageBox.warning(
                    self, "Se encontraron apartamentos duplicados",
                    "Este archivo tenía más de un registro para el mismo apto/casa. "
                    "Se conservó solo el primero de cada uno; se omitieron:\n\n"
                    + "\n".join(self.gestor_residentes.ultimos_duplicados_omitidos)
                )
        except ErrorResidentes as e:
            QMessageBox.critical(self, "Error al cargar", str(e))

    def accion_abrir_archivo_residentes(self):
        ruta, _ = QFileDialog.getOpenFileName(
            self, "Abrir archivo de residentes", "", "Excel/CSV (*.xlsx *.csv)"
        )
        if ruta:
            self._cargar_residentes_desde(ruta)

    def accion_guardar_residentes(self):
        try:
            self.gestor_residentes.guardar(self.ruta_archivo_residentes)
            QMessageBox.information(self, "Guardado", f"Archivo guardado en:\n{self.ruta_archivo_residentes}")
        except ErrorResidentes as e:
            QMessageBox.critical(self, "Error al guardar", str(e))

    def accion_guardar_como_residentes(self):
        ruta, _ = QFileDialog.getSaveFileName(
            self, "Guardar archivo de residentes", "residentes.xlsx", "Excel (*.xlsx);;CSV (*.csv)"
        )
        if not ruta:
            return
        try:
            self.gestor_residentes.guardar(ruta)
            self.ruta_archivo_residentes = ruta
            self.lbl_ruta_residentes.setToolTip(ruta)
            self._elidir_texto_label(self.lbl_ruta_residentes, ruta)
            almacenamiento.actualizar_valor("ultima_ruta_residentes", ruta)
            QMessageBox.information(self, "Guardado", f"Archivo guardado en:\n{ruta}")
        except ErrorResidentes as e:
            QMessageBox.critical(self, "Error al guardar", str(e))

    def _datos_residente_del_formulario(self) -> DatosResidente:
        return DatosResidente(
            apto=self.txt_apto.text(),
            propietario=self.txt_propietario.text(),
            identificacion=self.txt_identificacion.text(),
            correo=self.txt_correo_residente.text(),
            saldo=self.txt_saldo.text(),
            whatsapp=self.txt_whatsapp.text(),
            monto=self.txt_monto.text(),
        )

    def accion_agregar_residente(self):
        try:
            self.gestor_residentes.agregar(self._datos_residente_del_formulario())
            self._refrescar_tabla_residentes()
            self._limpiar_formulario_residente()
        except ErrorResidentes as e:
            QMessageBox.critical(self, "Datos inválidos", str(e))

    def accion_actualizar_residente(self):
        if self.indice_residente_seleccionado is None:
            QMessageBox.warning(self, "Sin selección", "Selecciona un residente del grid para actualizar.")
            return
        try:
            self.gestor_residentes.actualizar(
                self.indice_residente_seleccionado, self._datos_residente_del_formulario()
            )
            self._refrescar_tabla_residentes()
            self._limpiar_formulario_residente()
        except ErrorResidentes as e:
            QMessageBox.critical(self, "Datos inválidos", str(e))

    def accion_eliminar_residente(self):
        if self.indice_residente_seleccionado is None:
            QMessageBox.warning(self, "Sin selección", "Selecciona un residente del grid para eliminar.")
            return
        pregunta = "¿Eliminar el residente seleccionado?"
        if QMessageBox.question(self, "Confirmar", pregunta) != QMessageBox.StandardButton.Yes:
            return
        try:
            self.gestor_residentes.eliminar(self.indice_residente_seleccionado)
            self._refrescar_tabla_residentes()
            self._limpiar_formulario_residente()
        except ErrorResidentes as e:
            QMessageBox.critical(self, "Error", str(e))

    def _residente_seleccionado(self) -> dict | None:
        if self.indice_residente_seleccionado is None:
            QMessageBox.warning(self, "Sin selección", "Selecciona un residente del grid.")
            return None
        return self.gestor_residentes.residentes[self.indice_residente_seleccionado]

    # -- Cartas de moroso (Word) -- #
    def accion_elegir_plantilla_moroso(self):
        ruta, _ = QFileDialog.getOpenFileName(self, "Elegir plantilla de carta", "", "Word (*.docx)")
        if not ruta:
            return
        self.ruta_plantilla_moroso = ruta
        self.lbl_plantilla_moroso.setText(ruta)
        almacenamiento.actualizar_valor("ruta_plantilla_moroso", ruta)

    def accion_abrir_plantilla_moroso(self):
        try:
            if not os.path.exists(self.ruta_plantilla_moroso):
                crear_plantilla_default(self.ruta_plantilla_moroso, self.ruta_logo)
        except OSError as e:
            QMessageBox.critical(self, "Error", f"No se pudo crear la plantilla: {e}")
            return
        abierto = QDesktopServices.openUrl(QUrl.fromLocalFile(os.path.abspath(self.ruta_plantilla_moroso)))
        if not abierto:
            QMessageBox.information(
                self, "Plantilla lista",
                f"La plantilla está en:\n{os.path.abspath(self.ruta_plantilla_moroso)}\n\n"
                "Ábrela manualmente con Word para editarla."
            )

    def accion_regenerar_plantilla_con_logo(self):
        if not self.ruta_logo:
            QMessageBox.warning(
                self, "Sin logo",
                "Primero carga un logo en la pestaña Configuración."
            )
            return
        pregunta = (
            "Esto reemplaza por completo la plantilla actual por una nueva con el logo "
            "de fondo, el texto por defecto, y con los mismos marcadores. Si ya habías "
            "personalizado el texto de la carta, esos cambios se perderán. ¿Continuar?"
        )
        if QMessageBox.question(self, "Confirmar", pregunta) != QMessageBox.StandardButton.Yes:
            return
        try:
            crear_plantilla_default(self.ruta_plantilla_moroso, self.ruta_logo)
        except OSError as e:
            QMessageBox.critical(self, "Error", f"No se pudo crear la plantilla: {e}")
            return
        QMessageBox.information(self, "Plantilla regenerada", "La plantilla se regeneró con el logo actual.")

    def accion_generar_carta_moroso(self):
        residente = self._residente_seleccionado()
        if not residente:
            return
        if residente["Estado"] != config.ESTADO_MOROSO:
            if QMessageBox.question(
                self, "Residente al día",
                "Este residente no está marcado como 'Moroso'. ¿Generar la carta de todas formas?"
            ) != QMessageBox.StandardButton.Yes:
                return
        try:
            ruta_carta, advertencia = generar_carta_moroso_pdf(
                residente, self.ruta_plantilla_moroso,
                nombre_conjunto=self.nombre_conjunto, ruta_logo=self.ruta_logo,
            )
        except ErrorCartaMoroso as e:
            QMessageBox.critical(self, "Error", str(e))
            return
        mensaje = f"Se generó el archivo:\n{ruta_carta}"
        if advertencia:
            QMessageBox.warning(self, "Carta generada en Word", f"{mensaje}\n\n{advertencia}")
        else:
            QMessageBox.information(self, "Carta generada", mensaje)

    def accion_enviar_carta_moroso(self):
        if not self.cliente_correo:
            QMessageBox.warning(self, "No conectado", "Primero conecta tu cuenta en la pestaña Configuración.")
            return
        residente = self._residente_seleccionado()
        if not residente:
            return
        if not residente["Correo"].strip():
            QMessageBox.warning(self, "Falta correo", "Este residente no tiene un correo registrado.")
            return

        def tarea():
            ruta_carta, advertencia = generar_carta_moroso_pdf(
                residente, self.ruta_plantilla_moroso,
                nombre_conjunto=self.nombre_conjunto, ruta_logo=self.ruta_logo,
            )
            cuerpo = (
                f"Estimado(a) {residente['Propietario']},\n\nAdjunto encontrará el aviso de cartera "
                f"pendiente correspondiente al apartamento {residente['Apto']}.\n\n"
                f"Atentamente,\nAdministración - {self.nombre_conjunto}"
            )
            self.cliente_correo.enviar_correo(
                residente["Correo"], "Aviso de cartera vencida - Administración", cuerpo, ruta_carta
            )
            return residente["Correo"], advertencia

        def al_terminar(resultado):
            correo_destino, advertencia = resultado
            mensaje = f"Se envió la carta a {correo_destino}"
            if advertencia:
                QMessageBox.warning(self, "Enviado en Word", f"{mensaje}\n\n{advertencia}")
            else:
                QMessageBox.information(self, "Enviado", mensaje)

        self._ejecutar_en_hilo(tarea, al_terminar)

    def accion_generar_enviar_todas_cartas(self):
        if not self.cliente_correo:
            QMessageBox.warning(self, "No conectado", "Primero conecta tu cuenta en la pestaña Configuración.")
            return
        morosos = [r for r in self.gestor_residentes.residentes if r["Estado"] == config.ESTADO_MOROSO]
        if not morosos:
            QMessageBox.information(self, "Sin morosos", "No hay residentes marcados como 'Moroso' en el grid.")
            return
        if QMessageBox.question(
            self, "Confirmar envío masivo",
            f"Se generará y enviará la carta a los {len(morosos)} residentes marcados como "
            "'Moroso' que tengan correo registrado. ¿Deseas continuar?"
        ) != QMessageBox.StandardButton.Yes:
            return

        def tarea():
            enviados, sin_correo, sin_pdf, errores = 0, 0, 0, []
            for residente in morosos:
                if not residente["Correo"].strip():
                    sin_correo += 1
                    continue
                try:
                    ruta_carta, advertencia = generar_carta_moroso_pdf(
                        residente, self.ruta_plantilla_moroso,
                        nombre_conjunto=self.nombre_conjunto, ruta_logo=self.ruta_logo,
                    )
                    if advertencia:
                        sin_pdf += 1
                    cuerpo = (
                        f"Estimado(a) {residente['Propietario']},\n\nAdjunto encontrará el aviso de "
                        f"cartera pendiente correspondiente al apartamento {residente['Apto']}.\n\n"
                        f"Atentamente,\nAdministración - {self.nombre_conjunto}"
                    )
                    self.cliente_correo.enviar_correo(
                        residente["Correo"], "Aviso de cartera vencida - Administración", cuerpo, ruta_carta
                    )
                    enviados += 1
                except (ErrorCorreo, ErrorCartaMoroso) as e:
                    errores.append(f"{residente['Propietario']}: {e}")
            return enviados, sin_correo, sin_pdf, errores

        def al_terminar(resultado):
            enviados, sin_correo, sin_pdf, errores = resultado
            resumen = f"Enviadas: {enviados}\nSin correo registrado: {sin_correo}\nErrores: {len(errores)}"
            if sin_pdf:
                resumen += f"\n\n{sin_pdf} se enviaron en Word (no se pudieron convertir a PDF; revisa que Microsoft Word esté instalado)."
            if errores:
                resumen += "\n\n" + "\n".join(errores[:10])
            QMessageBox.information(self, "Envío masivo terminado", resumen)

        self._ejecutar_en_hilo(tarea, al_terminar)

    def accion_enviar_whatsapp_todos_morosos(self):
        morosos = [r for r in self.gestor_residentes.residentes if r["Estado"] == config.ESTADO_MOROSO]
        if not morosos:
            QMessageBox.information(self, "Sin morosos", "No hay residentes marcados como 'Moroso' en el grid.")
            return

        con_whatsapp = [r for r in morosos if r.get("WhatsApp", "").strip()]
        sin_whatsapp = len(morosos) - len(con_whatsapp)
        if not con_whatsapp:
            QMessageBox.warning(
                self, "Sin números de WhatsApp",
                "Ninguno de los residentes morosos tiene un número de WhatsApp registrado."
            )
            return

        pregunta = (
            f"Se generará la carta de {len(con_whatsapp)} residente(s) moroso(s) con "
            "WhatsApp registrado, y se abrirá una pestaña de WhatsApp Web por cada uno "
            "con el mensaje ya redactado (falta presionar enviar en cada chat)."
        )
        if sin_whatsapp:
            pregunta += f"\n\n{sin_whatsapp} moroso(s) no tienen WhatsApp registrado y se omitirán."
        pregunta += "\n\n¿Deseas continuar?"
        if QMessageBox.question(self, "Confirmar envío por WhatsApp", pregunta) != QMessageBox.StandardButton.Yes:
            return

        def tarea():
            generadas, sin_numero_valido, sin_pdf, errores = 0, 0, 0, []
            for residente in con_whatsapp:
                try:
                    _ruta_carta, advertencia = generar_carta_moroso_pdf(
                        residente, self.ruta_plantilla_moroso,
                        nombre_conjunto=self.nombre_conjunto, ruta_logo=self.ruta_logo,
                    )
                    if advertencia:
                        sin_pdf += 1
                    mensaje = (
                        f"Estimado(a) {residente['Propietario']}, le informamos que su unidad "
                        f"{residente['Apto']} presenta una cartera pendiente por concepto de "
                        f"cuota de administración, por un valor de "
                        f"{formatear_monto(residente.get('Saldo', ''))}. "
                        f"Le solicitamos ponerse al día a la mayor brevedad posible. "
                        f"Atentamente, Administración - {self.nombre_conjunto}."
                    )
                    enlace = url_whatsapp(residente["WhatsApp"], mensaje)
                    if not enlace:
                        sin_numero_valido += 1
                        continue
                    webbrowser.open_new_tab(enlace)
                    generadas += 1
                except ErrorCartaMoroso as e:
                    errores.append(f"{residente['Propietario']}: {e}")
            return generadas, sin_numero_valido, sin_pdf, errores

        def al_terminar(resultado):
            generadas, sin_numero_valido, sin_pdf, errores = resultado
            resumen = (
                f"Pestañas de WhatsApp abiertas: {generadas}\n"
                f"Sin WhatsApp registrado: {sin_whatsapp}\n"
                f"Números inválidos: {sin_numero_valido}\n"
                f"Errores al generar la carta: {len(errores)}"
            )
            if sin_pdf:
                resumen += f"\n\n{sin_pdf} carta(s) quedaron en Word (no se pudieron convertir a PDF; revisa que Microsoft Word esté instalado)."
            if errores:
                resumen += "\n\n" + "\n".join(errores[:10])
            QMessageBox.information(self, "Envío por WhatsApp", resumen)

        self._ejecutar_en_hilo(tarea, al_terminar)

    def accion_generar_word_todos_morosos(self):
        morosos = [r for r in self.gestor_residentes.residentes if r["Estado"] == config.ESTADO_MOROSO]
        if not morosos:
            QMessageBox.information(self, "Sin morosos", "No hay residentes marcados como 'Moroso' en el grid.")
            return
        try:
            ruta_salida = generar_listado_morosos_word(
                morosos, nombre_conjunto=self.nombre_conjunto, ruta_logo=self.ruta_logo,
            )
        except ErrorCartaMoroso as e:
            QMessageBox.critical(self, "Error", str(e))
            return
        QMessageBox.information(
            self, "Listado generado",
            f"Se generó el archivo:\n{ruta_salida}\n\nMorosos incluidos: {len(morosos)}"
        )


def main():
    app = QApplication(sys.argv)
    app.setStyleSheet(HOJA_DE_ESTILOS)
    ventana = VentanaPrincipal()
    ventana.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()

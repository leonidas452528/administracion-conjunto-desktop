"""
Apariencia visual de la aplicación: una paleta de colores neutra con un
solo color de acento, y una hoja de estilos (QSS, el "CSS" de Qt) que se
aplica a toda la ventana para que los botones, campos, pestañas y listas
se vean modernos y consistentes en vez del estilo por defecto del sistema
operativo.
"""

# Paleta de colores base. Un solo color de acento (azul) + escala de
# grises, más dos colores de estado (éxito/pendiente) para las etiquetas
# de "Al día"/"Moroso" y "Respondido"/"Pendiente".
FONDO_APP = "#F4F6FA"
FONDO_TARJETA = "#FFFFFF"
BORDE = "#E1E5EB"
TEXTO_PRIMARIO = "#1E2A38"
TEXTO_SECUNDARIO = "#6B7785"

ACENTO = "#2F6FED"
ACENTO_HOVER = "#255ACB"
ACENTO_PRESIONADO = "#1E48A3"

EXITO_FONDO = "#E6F7EE"
EXITO_TEXTO = "#1B8354"
ALERTA_FONDO = "#FFF4E5"
ALERTA_TEXTO = "#B25E00"
PELIGRO_FONDO = "#FDECEC"
PELIGRO_TEXTO = "#C0392B"

HOJA_DE_ESTILOS = f"""
QWidget {{
    background-color: {FONDO_APP};
    color: {TEXTO_PRIMARIO};
    font-size: 10.5pt;
}}

QMainWindow, QStatusBar {{
    background-color: {FONDO_APP};
}}

QStatusBar {{
    color: {TEXTO_SECUNDARIO};
}}

/* ---------------- Pestañas ---------------- */
QTabWidget::pane {{
    border: 1px solid {BORDE};
    border-radius: 10px;
    background-color: {FONDO_TARJETA};
    top: -1px;
}}

QTabBar::tab {{
    background: transparent;
    color: {TEXTO_SECUNDARIO};
    padding: 10px 20px;
    margin-right: 2px;
    font-weight: 600;
    border-bottom: 2px solid transparent;
}}

QTabBar::tab:selected {{
    color: {ACENTO};
    border-bottom: 2px solid {ACENTO};
}}

QTabBar::tab:hover {{
    color: {TEXTO_PRIMARIO};
}}

/* ---------------- Botones ---------------- */
QPushButton {{
    background-color: {ACENTO};
    color: white;
    border: none;
    border-radius: 7px;
    padding: 8px 16px;
    font-weight: 600;
}}

QPushButton:hover {{
    background-color: {ACENTO_HOVER};
}}

QPushButton:pressed {{
    background-color: {ACENTO_PRESIONADO};
}}

QPushButton:disabled {{
    background-color: #C7CEDA;
    color: #8A93A3;
}}

QPushButton[secundario="true"] {{
    background-color: #EEF1F6;
    color: {TEXTO_PRIMARIO};
}}

QPushButton[secundario="true"]:hover {{
    background-color: #E1E6EE;
}}

QPushButton[peligro="true"] {{
    background-color: {FONDO_TARJETA};
    color: {PELIGRO_TEXTO};
    border: 1px solid #F1C4C4;
}}

QPushButton[peligro="true"]:hover {{
    background-color: {PELIGRO_FONDO};
}}

/* ---------------- Campos de entrada ---------------- */
QLineEdit, QTextEdit, QComboBox, QSpinBox {{
    background-color: {FONDO_TARJETA};
    border: 1px solid #D8DEE7;
    border-radius: 7px;
    padding: 6px 9px;
    selection-background-color: {ACENTO};
    selection-color: white;
}}

QLineEdit:focus, QTextEdit:focus, QComboBox:focus, QSpinBox:focus {{
    border: 1px solid {ACENTO};
}}

QComboBox::drop-down {{
    border: none;
    width: 22px;
}}

/* ---------------- Paneles agrupados ---------------- */
QGroupBox {{
    background-color: {FONDO_TARJETA};
    border: 1px solid {BORDE};
    border-radius: 10px;
    margin-top: 16px;
    padding-top: 16px;
    font-weight: 600;
}}

QGroupBox::title {{
    subcontrol-origin: margin;
    left: 12px;
    padding: 0 6px;
    color: {TEXTO_PRIMARIO};
}}

QFrame#tarjeta {{
    background-color: {FONDO_TARJETA};
    border: 1px solid {BORDE};
    border-radius: 10px;
}}

QFrame#bannerEncabezado {{
    background-color: {FONDO_TARJETA};
    border-bottom: 1px solid {BORDE};
}}

QLabel#tituloEncabezado {{
    font-size: 14pt;
    font-weight: 700;
    color: {TEXTO_PRIMARIO};
}}

QLabel#subtituloEncabezado {{
    color: {TEXTO_SECUNDARIO};
}}

QLabel#marcoLogo {{
    background-color: {FONDO_APP};
    border: 1px dashed {BORDE};
    border-radius: 8px;
    color: {TEXTO_SECUNDARIO};
}}

/* ---------------- Tabla (grid de residentes) ---------------- */
QTableWidget {{
    background-color: {FONDO_TARJETA};
    border: 1px solid {BORDE};
    border-radius: 10px;
    gridline-color: #EEF1F6;
    selection-background-color: #E7EFFD;
    selection-color: {TEXTO_PRIMARIO};
}}

QTableWidget::item {{
    padding: 6px;
}}

QHeaderView::section {{
    background-color: #F7F9FC;
    color: {TEXTO_SECUNDARIO};
    padding: 9px;
    border: none;
    border-bottom: 1px solid {BORDE};
    font-weight: 600;
}}

/* ---------------- Lista de correos (estilo cliente de correo) ---------------- */
QListWidget {{
    background-color: {FONDO_TARJETA};
    border: 1px solid {BORDE};
    border-radius: 10px;
    padding: 4px;
    outline: none;
}}

QListWidget::item {{
    border-bottom: 1px solid #F0F2F6;
    padding: 0px;
}}

QListWidget::item:last {{
    border-bottom: none;
}}

QListWidget::item:selected {{
    background-color: #E7EFFD;
    border-radius: 8px;
}}

QListWidget::item:hover {{
    background-color: #F5F8FF;
    border-radius: 8px;
}}

QLabel[insignia="pendiente"] {{
    background-color: {ALERTA_FONDO};
    color: {ALERTA_TEXTO};
    border-radius: 9px;
    padding: 2px 10px;
    font-weight: 600;
    font-size: 8.5pt;
}}

QLabel[insignia="respondido"] {{
    background-color: {EXITO_FONDO};
    color: {EXITO_TEXTO};
    border-radius: 9px;
    padding: 2px 10px;
    font-weight: 600;
    font-size: 8.5pt;
}}

QLabel[insignia="moroso"] {{
    background-color: {PELIGRO_FONDO};
    color: {PELIGRO_TEXTO};
    border-radius: 9px;
    padding: 2px 10px;
    font-weight: 600;
    font-size: 8.5pt;
}}

QLabel[insignia="al_dia"] {{
    background-color: {EXITO_FONDO};
    color: {EXITO_TEXTO};
    border-radius: 9px;
    padding: 2px 10px;
    font-weight: 600;
    font-size: 8.5pt;
}}

/* ---------------- Textos con un rol específico (lista/detalle de correos) ---------------- */
QLabel[rol="asunto"] {{
    font-weight: 600;
    font-size: 10pt;
}}

QLabel[rol="meta"] {{
    color: {TEXTO_SECUNDARIO};
    font-size: 9pt;
}}

QLabel[rol="detalleAsunto"] {{
    font-weight: 700;
    font-size: 13pt;
}}

QLabel[rol="detalleMeta"] {{
    color: {TEXTO_SECUNDARIO};
    font-size: 9.5pt;
}}

QTextEdit#cuerpoDetalleCorreo {{
    border: none;
    background: transparent;
}}

QFrame#lineaDivisoria {{
    color: {BORDE};
}}

/* ---------------- Divisores y barras de desplazamiento ---------------- */
QSplitter::handle {{
    background-color: {BORDE};
}}

QScrollBar:vertical {{
    background: transparent;
    width: 10px;
    margin: 2px;
}}

QScrollBar::handle:vertical {{
    background: #C7CEDA;
    border-radius: 5px;
    min-height: 24px;
}}

QScrollBar::handle:vertical:hover {{
    background: #AAB4C4;
}}

QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
    height: 0px;
}}
"""


def marcar_boton_secundario(boton):
    """Aplica el estilo 'secundario' (más discreto) a un botón, para
    acciones que no son la principal de su grupo (por ejemplo, 'Eliminar
    plantilla' junto a 'Guardar como nueva plantilla')."""
    boton.setProperty("secundario", "true")


def marcar_boton_peligro(boton):
    """Aplica el estilo 'peligro' (rojo, discreto) a un botón de acciones
    destructivas o de eliminación permanente."""
    boton.setProperty("peligro", "true")

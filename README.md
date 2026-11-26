# Administración de Conjunto Residencial

Programa de escritorio en Python (interfaz gráfica con **PySide6**, la
librería oficial de Qt para Python, con un diseño visual propio tipo
aplicación moderna) para que el administrador de un conjunto residencial
pueda:

1. **Leer los correos** de su bandeja de Gmail en una vista tipo cliente
   de correo (lista + panel de detalle), responder a uno o varios correos
   seleccionados con el mensaje de "recibido, pronto será atendido" o con
   un **mensaje personalizado guardable** como plantilla reutilizable, y
   **exportar los correos seleccionados a un Word**.
2. **Gestionar un grid de residentes** (apartamento, propietario,
   identificación, correo y saldo — las mismas columnas del Excel de
   cartera que usa la administradora — más el estado Al día/Moroso
   calculado automáticamente) **sin permitir datos duplicados** (no se
   pueden registrar dos veces el mismo apto/casa), y generar **cartas de
   moroso en Word** a partir de una plantilla editable, enviables por
   correo una por una o a todos los morosos de una vez.
3. **Cargar el logo del conjunto** (PNG o JPG) para que aparezca en la
   propia aplicación y se incluya automáticamente en el PDF de estado de
   cuenta y en la plantilla de la carta de moroso.

## 1. Instalación

Requiere Python 3.10 o superior.

```bash
pip install -r requirements.txt
```

> **Nota:** `PySide6` (la interfaz gráfica) es una librería grande; la
> instalación puede tardar unos minutos la primera vez.

## 2. Configurar el correo de Gmail

El programa **no usa la contraseña normal de Gmail**. Usa una "contraseña
de aplicación", que es más segura porque se puede revocar en cualquier
momento sin cambiar la contraseña principal.

1. Activa la verificación en 2 pasos en la cuenta de Gmail:
   https://myaccount.google.com/security
2. Genera una contraseña de aplicación en:
   https://myaccount.google.com/apppasswords
3. Copia esa contraseña de 16 caracteres; la usarás en la pestaña
   **Configuración** del programa (no la contraseña normal de la cuenta).
4. Presiona **"Guardar credenciales (permanente)"** para no tener que
   volver a escribirlas la próxima vez que abras el programa, o
   simplemente **"Conectar"** si prefieres ingresarlas de nuevo cada vez.

Al guardarla, la contraseña queda **cifrada en el almacén de credenciales
del sistema operativo** (Credential Locker en Windows, Llavero en macOS,
Secret Service/GNOME Keyring en Linux) — el mismo mecanismo que usan
aplicaciones como VS Code o Docker Desktop para guardar tokens. Nunca
queda escrita en texto plano en un archivo, y solo se guarda cuando
presionas el botón "Guardar credenciales"; si no lo haces, el programa la
pide de nuevo cada vez que se abre.

> En Linux, si no hay un gestor de llaves activo, el guardado permanente
> puede fallar; el programa lo indica con un mensaje claro y sigue
> funcionando igual pidiendo las credenciales en cada sesión. Se puede
> instalar un backend alternativo con `pip install keyrings.alt`.

## 3. Ejecutar el programa

```bash
python main.py
```

Se abrirá la ventana con un encabezado (logo + nombre del conjunto) y tres
pestañas:

### Configuración
Conectar la cuenta de Gmail, definir el nombre del conjunto residencial, y
**cargar el logo** del conjunto (PNG o JPG) con una vista previa. El logo
se guarda dentro de la carpeta del programa (`logo/`) y aparece:
- en el encabezado de la propia aplicación,
- en el PDF de estado de cuenta (arriba a la izquierda),
- en la plantilla de Word de la carta de moroso (para que la
  administradora pueda reubicarlo o quitarlo libremente en Word).

### Correos
Vista tipo cliente de correo: una lista a la izquierda (asunto, remitente,
fecha y un adelanto del mensaje, con una etiqueta de "Pendiente" o
"Respondido") y un panel de detalle a la derecha con el correo completo.

- Cargar los correos más recientes de la bandeja de entrada.
- Seleccionar uno o varios correos (Ctrl+clic o Shift+clic) y:
  - Elegir una **plantilla de mensaje** guardada (por ejemplo, la de
    "recibido, pronto será atendido" que viene por defecto) o escribir un
    **mensaje personalizado** en el cuadro de texto.
  - Guardar ese mensaje como una nueva plantilla reutilizable, o
    actualizar/eliminar una plantilla existente, para no tener que
    volver a escribir el mismo texto cada vez.
  - **Enviar a seleccionados**: responde el mensaje elegido a todos los
    correos marcados.
  - **Guardar seleccionados en Word**: exporta los correos elegidos (con
    remitente, asunto y cuerpo) a un archivo `.docx`.

### Plantilla / Administración
Grid de residentes con las columnas: Apto, Propietario, Identificación,
Correo y Saldo (iguales a las del Excel de cartera de la administradora),
más el Estado (Al día / Moroso) calculado automáticamente. Al final del
formulario hay dos campos opcionales que no vienen en esa plantilla —
WhatsApp y Monto Administración — solo para quien quiera seguir usando el
envío de cartas por WhatsApp o llevar una cuota general aparte.

- **No se permiten apartamentos duplicados**: si intentas agregar (o
  cargar desde un archivo) dos registros con el mismo apto/casa, el
  programa lo bloquea y te indica que uses "Actualizar" en su lugar. Al
  abrir un archivo con duplicados, se avisa cuáles se omitieron.
- **Filtro "Mostrar"** arriba del grid: "Todos", "Solo morosos" o "Solo
  al día", para revisar rápido solo el grupo que interesa sin tener que
  buscar entre todos los residentes.
- **Agregar / Actualizar / Eliminar** residentes desde el formulario
  superior (selecciona una fila del grid para editarla).
- **Cartas de moroso (PDF, a partir de una plantilla Word)**:
  - El programa trae una **plantilla de Word editable** por defecto
    (`plantillas/carta_moroso.docx`), con marcadores como `{{NOMBRE}}`,
    `{{APTO}}`, `{{IDENTIFICACION}}`, `{{MONTO_MORA}}`, `{{FECHA}}` y
    `{{NOMBRE_CONJUNTO}}`.
  - Botón **"Crear / abrir plantilla en Word"**: la abre directamente en
    Word para que la administradora la personalice a su gusto (texto,
    firma, etc.) sin tocar el código.
  - Botón **"Regenerar plantilla con el logo actual"**: recrea la
    plantilla por defecto con el logo cargado en Configuración (útil si
    cargaste el logo después de que la plantilla ya existía). Esto
    reemplaza cualquier personalización previa del texto, así que el
    programa pide confirmación antes de hacerlo.
  - Botón **"Elegir plantilla de Word..."**: permite usar otra plantilla
    distinta a la de por defecto.
  - Con un residente seleccionado en el grid, **"Generar carta"** crea la
    carta ya con sus datos **en PDF** (a partir de la plantilla de Word);
    **"Enviar carta por correo"** la envía como adjunto; **"Generar y
    enviar a todos los morosos"** repite el proceso para todos los
    residentes marcados como "Moroso" que tengan correo registrado. La
    conversión a PDF usa Microsoft Word por dentro (vía la librería
    `docx2pdf`), así que **Word debe estar instalado** en el computador;
    si no lo está, el programa avisa con un mensaje claro y conserva la
    carta en Word como respaldo en vez de fallar en silencio.
  - Botón **"Generar Word con todos los morosos"**: junta la carta de
    cada residente moroso en un solo documento Word (una tras otra,
    separadas por salto de página), para que la administradora pueda
    revisarlas o imprimirlas todas de una vez sin abrir un archivo por
    cada persona. A diferencia de las demás, esta queda en Word (no en
    PDF), tal como se pidió.

## 4. Datos de los residentes (grid)

Los datos se guardan en un archivo Excel (`.xlsx`) o CSV, editable también
fuera del programa (por ejemplo en Excel). El programa acepta directamente
el Excel de 5 columnas que entrega la administradora (Apto, Propietario,
Identificacion, Correo, Saldo) — las columnas Estado, WhatsApp y Monto
Administración se completan solas si no vienen en el archivo. Incluye
también un archivo de ejemplo (`residentes.xlsx` / `residentes.csv`) con
cuatro residentes de muestra (uno marcado como moroso) que puedes editar,
borrar o reemplazar por los datos reales.

| Apto | Propietario | Identificacion | Correo | Saldo | Estado | WhatsApp | Monto Administración |
|------|-------------|-----------------|--------|-------|--------|----------|------------------------|

## 5. Estructura del proyecto

```
administracion_conjunto/
├── main.py              # Interfaz gráfica (PySide6) - punto de entrada
├── estilos.py             # Paleta de colores y hoja de estilos (QSS) de la app
├── config.py               # Configuración general (servidores, mensajes, rutas)
├── almacenamiento.py        # Contraseña de Gmail (keyring) + plantillas/ajustes (JSON)
├── email_utils.py             # Conexión IMAP/SMTP con Gmail, lectura y envío de correos
├── residentes.py                # Grid de residentes (Excel/CSV), sin duplicados
├── pdf_generator.py               # PDF de estado de cuenta (con logo opcional)
├── carta_moroso.py                  # Plantilla Word editable + generación de cartas
├── exportar_correos.py               # Exportar correos seleccionados a Word
├── utilidades.py                      # Funciones compartidas (formato de moneda, recortes)
├── hilos.py                            # Ejecuta tareas de red sin congelar la interfaz
├── plantillas/carta_moroso.docx         # Plantilla de carta por defecto (editable)
├── logo/                                 # Copia local del logo cargado (PNG/JPG)
├── residentes.xlsx / .csv                # Datos de ejemplo de residentes
├── .pylintrc                              # Configuración de análisis de calidad de código
├── requirements.txt
└── README.md
```

## 6. Personalizar textos

Puedes editar libremente en `config.py`:

- `MENSAJE_RESPUESTA_AUTOMATICA`: el texto de la plantilla de mensaje
  "recibido" por defecto (las demás plantillas se administran desde la
  propia interfaz, en la pestaña Correos).
- `NOMBRE_CONJUNTO`: el nombre por defecto del conjunto residencial
  (también editable desde la pestaña Configuración).
- `CANTIDAD_CORREOS_POR_DEFECTO`: cuántos correos se cargan por defecto.

La carta de moroso se personaliza directamente en Word, abriendo
`plantillas/carta_moroso.docx` con el botón "Crear / abrir plantilla en
Word" del programa. Los colores y el estilo visual de toda la aplicación
se pueden ajustar editando la paleta al inicio de `estilos.py`.

## 7. Calidad de código

El proyecto se revisó con `pylint` (incluido en `requirements.txt` como
herramienta de desarrollo opcional) usando la configuración de
`.pylintrc`, que documenta y calibra las advertencias específicas de una
aplicación de escritorio con Qt (por ejemplo, los falsos positivos que
pylint genera al analizar estáticamente una librería compilada como
PySide6). Para volver a analizarlo:

```bash
pip install pylint
pylint config.py almacenamiento.py email_utils.py residentes.py \
       pdf_generator.py carta_moroso.py exportar_correos.py hilos.py \
       utilidades.py estilos.py main.py
```

## 8. Notas de seguridad

- Nunca compartas tu contraseña de aplicación de Gmail con nadie.
- Si sospechas que una contraseña de aplicación quedó expuesta, revócala
  en https://myaccount.google.com/apppasswords, genera una nueva, y
  presiona "Eliminar credenciales guardadas" en el programa (así se
  borra también la que quedó guardada localmente).
- El guardado permanente conviene sobre todo en un computador de uso
  personal de la administradora. Si el programa se usa en un equipo
  compartido, es más seguro no guardar las credenciales (usar solo
  "Conectar") y escribirlas cada vez.
- Este programa envía correos reales desde la cuenta configurada: revisa
  bien la lista de destinatarios antes de usar "Generar y enviar a todos"
  o "Generar y enviar a todos los morosos".

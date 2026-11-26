"""
Utilidad para ejecutar operaciones lentas (IMAP, SMTP, IA) en un hilo
aparte, para que la interfaz gráfica nunca se congele mientras el
programa habla con Gmail o con Gemini.
"""

from PySide6.QtCore import QThread, Signal


class TareaEnHilo(QThread):  # pylint: disable=too-few-public-methods
    """Ejecuta `funcion(*args, **kwargs)` en un hilo secundario.

    Emite `resultado` con el valor devuelto por la función si todo salió
    bien, o `error` con el mensaje de la excepción si algo falló. Nunca
    debe tocar directamente widgets de la interfaz desde `run()`; para eso
    están las señales, que Qt entrega de forma segura al hilo principal.

    Solo tiene un método público (`run`) porque así lo exige QThread: el
    resto de su comportamiento se expone mediante señales, no métodos.
    """

    resultado = Signal(object)
    error = Signal(str)

    def __init__(self, funcion, *args, **kwargs):
        super().__init__()
        self.funcion = funcion
        self.args = args
        self.kwargs = kwargs

    def run(self):
        # pylint: disable=broad-exception-caught
        # Se captura cualquier excepción a propósito: esta clase es el
        # único puente entre el hilo secundario y la interfaz, y cualquier
        # error debe llegar como mensaje a la administradora en vez de
        # hacer fallar el hilo en silencio.
        try:
            valor = self.funcion(*self.args, **self.kwargs)
        except Exception as e:
            self.error.emit(str(e))
        else:
            self.resultado.emit(valor)

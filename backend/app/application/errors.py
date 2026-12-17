class ProcessingError(Exception):
    """Error público estable: nunca contiene documentos, credenciales ni respuesta LLM."""

    def __init__(self, code: str, message: str, *, retryable: bool = False):
        super().__init__(message)
        self.code = code
        self.message = message
        self.retryable = retryable

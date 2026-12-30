class ServiceError(Exception):
    """A user-facing problem (bad input, out of stock, ...). The message is safe to show."""

    def __init__(self, message, code="invalid"):
        super().__init__(message)
        self.message = message
        self.code = code

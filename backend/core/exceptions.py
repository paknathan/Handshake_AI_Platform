"""
Domain errors raised by the service layer.

Services know nothing about HTTP; they raise these, and main.py registers one
handler that turns them into JSON responses with the matching status code.
The response body is always {"detail": "<message>"}, the same shape FastAPI
uses for its own errors.
"""


class DomainError(Exception):
    status_code = 400

    def __init__(self, message: str):
        super().__init__(message)
        self.message = message


class BadRequestError(DomainError):
    """The request is understood but not allowed (duplicate email, deadline passed, ...)."""
    status_code = 400


class AuthenticationError(DomainError):
    """Not logged in, wrong credentials, or logged in as the wrong role."""
    status_code = 401


class NotFoundError(DomainError):
    """The resource doesn't exist -- or belongs to someone else (we never reveal which)."""
    status_code = 404


class PayloadTooLargeError(DomainError):
    status_code = 413


class ServiceUnavailableError(DomainError):
    """A dependency (such as the message broker) is down: nothing was changed, the client may retry."""
    status_code = 503

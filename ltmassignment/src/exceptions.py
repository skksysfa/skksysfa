class TriageError(Exception):
    """Base class for all recoverable assistant errors."""


class ValidationError(TriageError):
    """Raised when an incoming message payload is malformed or incomplete."""


class ToolExecutionError(TriageError):
    """Raised when a tool adapter fails to complete a requested action."""


class UnsupportedToolActionError(TriageError):
    """Raised when the registry is asked for an unknown tool or action."""

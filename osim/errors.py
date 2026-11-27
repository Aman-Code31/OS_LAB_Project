"""Custom exception hierarchy so callers can distinguish failure types."""


class OSimError(Exception):
    """Base class for every error raised intentionally by OSim."""


class ValidationError(OSimError):
    """User supplied data is malformed or outside the allowed range."""


class DataFileError(OSimError):
    """An input file is missing, unreadable or not valid JSON."""


class BridgeError(OSimError):
    """A Bash helper script failed, timed out or returned bad output."""

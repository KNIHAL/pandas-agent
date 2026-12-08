"""Domain errors for the settings module."""

from __future__ import annotations


class ProviderNotFoundError(Exception):
    pass


class MappingNotFoundError(Exception):
    pass


class ConnectionNotFoundError(Exception):
    pass

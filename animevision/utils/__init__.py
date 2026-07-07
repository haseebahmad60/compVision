"""Pure utility functions and the configured logger.

Functions here must be pure (no side effects, no I/O) so they are trivial to
unit-test. The one exception is ``logger.py``, which configures logging.
"""
from animevision.utils.filters import OneEuroFilter

__all__ = ["OneEuroFilter"]

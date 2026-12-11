"""Add-on system: every source of catalogues, metadata, streams or subtitles is an add-on."""

from .base import Addon  # noqa: F401
from .registry import AddonRegistry, build_registry  # noqa: F401

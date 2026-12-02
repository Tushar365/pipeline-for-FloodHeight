"""Source adapters. Each dataset is wrapped behind the Adapter protocol."""

from flooddepth.sources.base import Adapter, AdapterError

__all__ = ["Adapter", "AdapterError"]

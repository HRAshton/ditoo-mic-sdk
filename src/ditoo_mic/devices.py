"""Compatibility exports for device discovery and registry."""
from .device.models import Device, recognized_model
from .device.registry import Registry, discovered
from .device.paths import home, private_home

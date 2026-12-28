"""Stable CLI entry point and compatibility exports."""
from .main import main
from .parser import parser, Parser, MANAGEMENT, COMMANDS
from .handlers import build, emit
from .context import selection, session
from .management import manage

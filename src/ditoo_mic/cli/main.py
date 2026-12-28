"""CLI entry point and exit-code mapping."""
import sys
from ..daemon.server import serve
from ..protocol import ProtocolError
from .parser import parser
from .handlers import execute, emit


def main(argv=None):
    if (sys.argv[1:] if argv is None else argv) == ["--serve-internal"]:
        serve()
        return 0
    try:
        return execute(parser().parse_args(argv))
    except ValueError as exc:
        emit({"ok": False, "error": str(exc), "type": type(exc).__name__})
        return 4 if isinstance(exc, ProtocolError) else 2
    except OSError as exc:
        emit({"ok": False, "error": str(exc), "type": type(exc).__name__})
        return 3

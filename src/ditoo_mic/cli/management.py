"""Device management, diagnostics and legacy host radio CLI."""
import sys
from time import monotonic, sleep
from ..daemon.rpc import ensure_server, rpc, ServerUnavailable
from ..diagnostics import doctor, offline_test, hardware_test
from ..integrations.host_radio import validate_url
from .context import selection, session

def manage(a):
    name = a.command
    if name == "version":
        from importlib.metadata import version
        return {"version": version("ditoo-mic-sdk")}
    if name in ("doctor", "test"):
        if name == "test" and a.interactive and (not a.hardware or not sys.stdin.isatty()):
            raise ValueError("--interactive requires --hardware and a terminal")
        result = doctor() if name == "doctor" else {"checks": offline_test()}
        if a.hardware:
            if a.dry_run:
                raise ValueError("hardware tests are incompatible with --dry-run")
            with session(a) as client:
                if name == "doctor":
                    result["device"] = client.get_display_status()
                    result["hardware_tested"] = True
                else:
                    result["checks"] += hardware_test(client, a.feature, a.interactive)
        return result
    if name == "radio":
        if a.action == "play":
            validate_url(a.url)
        elif a.url is not None:
            raise ValueError("URL only accepted for radio play")
        if a.dry_run:
            return {"status": "dry-run", "action": a.action, "routing": "host audio", "fm": False}
    elif a.dry_run:
        raise ValueError("server management does not support --dry-run")
    if a.no_server:
        raise ValueError("this command needs the local server")
    if name == "kill-server":
        try:
            return rpc("shutdown")
        except ServerUnavailable:
            return {"status": "not-running"}
    ensure_server()
    if name == "start-server":
        return rpc("ping")
    if name == "devices":
        return {"devices": rpc("devices")}
    if name == "logcat":
        return {"events": rpc("logs")}
    if name == "radio":
        return rpc("radio-" + a.action, url=a.url)
    options = selection(a, getattr(a, "device", None))
    if name == "alias":
        return rpc("alias", alias=a.alias_name, **options)
    if name == "get-state":
        return rpc("state", **options)
    if name == "wait-for-device":
        if not 0 < a.wait <= 300:
            raise ValueError("--wait must be 1..300 seconds")
        deadline = monotonic() + a.wait
        while True:
            try:
                return rpc("probe", **{**options, "timeout": min(a.timeout, max(.1, deadline - monotonic()))})
            except OSError:
                if monotonic() >= deadline:
                    raise TimeoutError("no responding device before deadline")
                sleep(min(.5, max(0, deadline - monotonic())))
    return rpc(name, **options)

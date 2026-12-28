"""Remote SDK facade; shares DeviceAPI with direct clients."""
from ..client import DeviceAPI
from . import rpc as rpc_module

class RemoteBackend:
    """Backend using authenticated local RPC."""
    def __init__(self, selector=None, *, model=None, channel=None, timeout=5):
        self.selection = {"selector": selector, "model": model, "channel": channel, "timeout": timeout}
        self.target = None
        self.model = model or "DitooMic"

    def __enter__(self):
        rpc_module.ensure_server()
        self.target = rpc_module.rpc("open", **self.selection)["device"]
        self.model = self.target["model"]
        return self

    def __exit__(self, *exc):
        self.target = None

    def call(self, op, **data):
        if self.target is None:
            raise OSError("remote client not entered")
        return rpc_module.rpc(op, target=self.target, timeout=self.selection["timeout"], **data)

    def send(self, frame):
        self.call("send", frame=frame.encode().hex())

    def request(self, frame):
        return bytes.fromhex(self.call("request", frame=frame.encode().hex())["hex"])

    def show_packets(self, frames, *, switch=True):
        self.call("display", packets=[f.encode().hex() for f in frames], switch=switch)

    def list_sd(self, start=0, limit=100):
        return self.call("sd-list", start=start, limit=limit)


    def save_encoded_animation(self,encoded,slot,*,allow_experimental=False):
        return self.call("slot-upload",encoded=encoded.hex(),slot=slot,
                         allow_experimental=allow_experimental)

    def send_assets(self,frames,*,allow_experimental=False):
        return self.call("asset-upload",packets=[f.encode().hex() for f in frames],
                         allow_experimental=allow_experimental)

    def list_celebrations(self):
        return self.call("celebration-list")


class RemoteClient(DeviceAPI):
    """Public SDK client backed by the shared local daemon."""
    def __init__(self, selector=None, *, model=None, channel=None, timeout=5):
        super().__init__(RemoteBackend(selector, model=model, channel=channel, timeout=timeout))

    @property
    def selection(self):
        return self.backend.selection

    @property
    def target(self):
        return self.backend.target

    def call(self, op, **data):
        return self.backend.call(op, **data)

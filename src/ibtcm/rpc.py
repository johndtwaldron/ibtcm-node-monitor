import base64
import json
from urllib.request import Request, urlopen


class BitcoinRpc:
    def __init__(self, url: str, username: str, password: str, timeout: float = 15.0):
        self.url = url
        self.timeout = timeout
        self.authorization = base64.b64encode(f"{username}:{password}".encode()).decode()

    def call(self, method: str, params: list | None = None):
        body = json.dumps({"jsonrpc": "2.0", "id": "ibtcm", "method": method, "params": params or []}).encode()
        request = Request(
            self.url,
            data=body,
            headers={"Authorization": f"Basic {self.authorization}", "Content-Type": "application/json"},
        )
        with urlopen(request, timeout=self.timeout) as response:
            result = json.load(response)
        if result.get("error"):
            raise RuntimeError(f"Bitcoin Core RPC error: {result['error']}")
        return result["result"]

    def block_at_height(self, height: int) -> dict:
        block_hash = self.call("getblockhash", [height])
        return self.call("getblock", [block_hash, 2])

"""Local unauthenticated loopback proxy that injects GLM Bearer authentication.

google-antigravity 0.1.24's LocalOpenAIAgentConfig only forwards ``base_url``
and ``model`` (via GemmaEndpoint) without ``api_key`` or custom HTTP headers.
This lightweight stdlib proxy listens on 127.0.0.1 with an ephemeral port,
injects ``Authorization: Bearer <GLM_API_KEY>``, and streams responses back.
"""

from collections.abc import Iterator
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import threading
import urllib.error
import urllib.request

DEFAULT_GLM_BASE_URL = "https://open.bigmodel.cn/api/paas/v4"
_HOP_BY_HOP_HEADERS = {
    "connection",
    "keep-alive",
    "proxy-authenticate",
    "proxy-authorization",
    "te",
    "trailers",
    "transfer-encoding",
    "upgrade",
    "content-length",
    "content-encoding",
}


def _build_target_url(upstream_base_url: str, incoming_path: str) -> str:
    base = upstream_base_url.rstrip("/")
    path = incoming_path
    if path.startswith("/v1/"):
        path = path[3:]
    elif path == "/v1":
        path = ""
    if not path.startswith("/") and path:
        path = "/" + path
    return f"{base}{path}"


def _make_handler(api_key: str, upstream_base_url: str) -> type[BaseHTTPRequestHandler]:
    class _GlmProxyHandler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def _forward(self) -> None:
            target_url = _build_target_url(upstream_base_url, self.path)
            content_length = int(self.headers.get("Content-Length", "0") or 0)
            body = self.rfile.read(content_length) if content_length > 0 else None

            headers = {
                "Authorization": f"Bearer {api_key}",
                "Accept-Encoding": "identity",
            }
            content_type = self.headers.get("Content-Type")
            if content_type:
                headers["Content-Type"] = content_type
            accept = self.headers.get("Accept")
            if accept:
                headers["Accept"] = accept

            req = urllib.request.Request(
                target_url,
                data=body,
                headers=headers,
                method=self.command,
            )

            try:
                with urllib.request.urlopen(req, timeout=120) as resp:
                    self._relay_response(resp.status, resp.headers.items(), resp)
            except urllib.error.HTTPError as exc:
                self._relay_response(exc.code, exc.headers.items(), exc)
            except Exception as exc:  # pragma: no cover - network/socket errors
                payload = f'{{"error": {{"message": "{exc}"}}}}'.encode("utf-8")
                self.send_response(502)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(payload)))
                self.send_header("Connection", "close")
                self.end_headers()
                self.wfile.write(payload)
                self.wfile.flush()

        def _relay_response(self, status: int, raw_headers, stream) -> None:
            self.send_response(status)
            for key, value in raw_headers:
                if key.lower() in _HOP_BY_HOP_HEADERS:
                    continue
                self.send_header(key, value)
            self.send_header("Connection", "close")
            self.end_headers()

            while True:
                chunk = stream.read(4096)
                if not chunk:
                    break
                self.wfile.write(chunk)
                self.wfile.flush()

        def do_GET(self) -> None:
            self._forward()

        def do_POST(self) -> None:
            self._forward()

        def log_message(self, format: str, *args) -> None:
            # Suppress noisy per-request stderr logs in CLI chat mode.
            pass

    return _GlmProxyHandler


@contextmanager
def local_glm_proxy(
    api_key: str,
    upstream_base_url: str = DEFAULT_GLM_BASE_URL,
) -> Iterator[str]:
    """Start a temporary loopback OpenAI-compatible proxy for GLM.

    Yields:
        A local base URL ending with ``/v1`` suitable for ``LocalOpenAIAgentConfig``.
    """
    handler = _make_handler(api_key=api_key, upstream_base_url=upstream_base_url)
    server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{port}/v1"
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)

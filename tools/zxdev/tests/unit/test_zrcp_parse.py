import socketserver
import threading

import pytest

from zxdev.zrcp import Zrcp, ZrcpError, kv, kv_tail


def test_kv():
    assert kv("a=1 b=xyz junk c=") == {"a": "1", "b": "xyz", "c": ""}
    assert kv("x=a=b") == {"x": "a=b"}


def test_kv_tail():
    assert kv_tail("stopped break=PC=8000H hit", "break") == "PC=8000H hit"
    assert kv_tail("a=1", "b") is None
    assert kv_tail("xbreak=1", "break") is None


class _Handler(socketserver.StreamRequestHandler):
    def handle(self):
        self.wfile.write(b"Welcome\ncommand> ")
        for line in self.rfile:
            cmd = line.decode().strip()
            if cmd.startswith("bad"):
                self.wfile.write(b"ERROR: nope\ncommand> ")
            elif cmd == "step":
                self.wfile.write(b"stepped\ncommand@cpu-step> ")
            else:
                self.wfile.write(f"echo {cmd}\ncommand> ".encode())


@pytest.fixture
def server():
    srv = socketserver.ThreadingTCPServer(("127.0.0.1", 0), _Handler)
    srv.daemon_threads = True
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield srv.server_address[1]
    srv.shutdown()
    srv.server_close()


def test_cmd_roundtrip_and_errors(server):
    z = Zrcp(server, connect_timeout=5)
    try:
        assert z.cmd("hello world").strip() == "echo hello world"
        assert not z.step_mode
        z.cmd("step")
        assert z.step_mode
        with pytest.raises(ZrcpError, match="nope"):
            z.cmd("bad cmd")
        assert z.cmd("bad cmd", check=False).startswith("ERROR")
        with pytest.raises(ValueError):
            z.cmd("a\nb")
    finally:
        z.close()

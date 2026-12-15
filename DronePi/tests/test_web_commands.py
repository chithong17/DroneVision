"""Unit tests cho API điều khiển từ xa trên Web Monitor (/api/command)."""

import json
import sys
import urllib.error
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.config_loader import WebStreamConfig
from src.ui.web_stream import WebStreamServer


def test_web_command_api_enqueues_valid_actions_and_rejects_invalid():
    server = WebStreamServer(WebStreamConfig(enabled=True, host="127.0.0.1", port=0))
    server.start()
    try:
        port = server._server.server_address[1]
        url = f"http://127.0.0.1:{port}/api/command"

        for action in ("start", "toggle_yolo", "failsafe", "reset"):
            req = urllib.request.Request(
                url,
                data=json.dumps({"action": action}).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=2.0) as resp:
                assert resp.status == 200
                body = json.loads(resp.read().decode("utf-8"))
                assert body["ok"] is True
                assert body["action"] == action

        assert server.pop_command() == "start"
        assert server.pop_command() == "toggle_yolo"
        assert server.pop_command() == "failsafe"
        assert server.pop_command() == "reset"
        assert server.pop_command() is None

        # Lệnh không hợp lệ phải trả HTTP 400
        bad_req = urllib.request.Request(
            url,
            data=json.dumps({"action": "fly_to_mars"}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            urllib.request.urlopen(bad_req, timeout=2.0)
            assert False, "Phải trả lỗi 400 cho action không hợp lệ"
        except urllib.error.HTTPError as err:
            assert err.code == 400
    finally:
        server.stop()

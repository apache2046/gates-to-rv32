"""rv_fetch.py 的测试：在本机开一个小服务器，让它断线、不认断点、给错文件，看下载怎么应付。不访问外网。

    python3 tools/tests/test_rvfetch.py
"""
from __future__ import annotations

import contextlib
import hashlib
import io
import sys
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import rv_fetch  # noqa: E402

DATA = bytes(i * 7 % 251 for i in range(300_000))
GOOD = hashlib.sha256(DATA).hexdigest()
checks, failures = 0, []


class Server(BaseHTTPRequestHandler):
    """cuts：每次请求在发了多少字节以后断线（None 是不断）；ranges：认不认 Range；asked：收到过的请求。"""
    cuts: list = []
    ranges = True
    asked: list = []

    def do_GET(self) -> None:                                    # noqa: N802
        wanted = self.headers.get("Range")
        Server.asked.append(wanted)
        if self.path == "/missing":
            return self.send_error(404)
        start = int(wanted[len("bytes="):-1]) if wanted and Server.ranges else 0
        if wanted and Server.ranges and start >= len(DATA):
            return self.send_error(416)
        body = DATA[start:]
        self.send_response(206 if wanted and Server.ranges else 200)
        self.send_header("Content-Length", str(len(body)))       # 说好了有这么多……
        self.end_headers()
        cut = Server.cuts.pop(0) if Server.cuts else None
        self.wfile.write(body[:cut])                             # ……却可能只发一半就断线
        self.close_connection = True

    def log_message(self, *args) -> None:
        pass


def check(ok: bool, what: str) -> None:
    global checks
    checks += 1
    if not ok:
        failures.append(what)


def fetch(url: str, dest: Path, digest: str = GOOD, tries: int = 5) -> tuple[bool, str]:
    """下载一次：成功没有，说了什么。"""
    text = io.StringIO()
    try:
        with contextlib.redirect_stdout(text):
            rv_fetch.download(url, dest, digest, tries)
    except SystemExit as e:
        return False, text.getvalue() + str(e)
    return True, text.getvalue()


def main() -> int:
    server = HTTPServer(("127.0.0.1", 0), Server)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{server.server_port}/file"
    rv_fetch.WAIT = 0                                            # 重试之前不用等

    with tempfile.TemporaryDirectory() as tmp:
        def case(name: str, cuts: list, ranges: bool = True, part: bytes = b"") -> Path:
            """准备一种情形：服务器的脾气，和上次留下的半个文件。"""
            Server.cuts, Server.ranges, Server.asked = cuts, ranges, []
            dest = Path(tmp) / name / "file.bin"
            dest.parent.mkdir()
            if part:
                dest.with_name("file.bin.part").write_bytes(part)
            return dest

        def whole(dest: Path) -> bool:
            alone = len(list(dest.parent.iterdir())) == 1        # 没有留下 .part
            return dest.exists() and dest.read_bytes() == DATA and alone

        dest = case("plain", [])
        ok, text = fetch(url, dest)
        check(ok and whole(dest) and Server.asked == [None], f"正常下载：{Server.asked} {text}")
        ok, text = fetch(url, dest)
        check(ok and "已有" in text and Server.asked == [None], f"已经有了还去下载：{Server.asked}")
        dest.write_bytes(DATA[:-1])
        ok, text = fetch(url, dest)
        check(ok and whole(dest), f"已有的文件是坏的：应当重新下载：{text}")

        dest = case("cut", [100_000, 50_000])
        ok, text = fetch(url, dest)
        check(ok and whole(dest), f"断线两次：{text}")
        check(Server.asked == [None, "bytes=100000-", "bytes=150000-"],
              f"断线以后应当从断点继续，请求却是 {Server.asked}")

        dest = case("again", [], part=DATA[:123_456])
        ok, text = fetch(url, dest)
        check(ok and whole(dest) and Server.asked == ["bytes=123456-"],
              f"接着上次的：{Server.asked} {text}")

        dest = case("no-range", [100_000], ranges=False)
        ok, text = fetch(url, dest)
        check(ok and whole(dest), f"服务器不认断点，应当从头来：{text}")

        dest = case("complete", [], part=DATA)
        ok, text = fetch(url, dest)
        check(ok and whole(dest), f"上次已经下完，只差核对：{text}")

        dest = case("wrong", [])
        ok, text = fetch(url, dest, digest="0" * 64)
        check(not ok and "sha256 不对" in text and not list(dest.parent.iterdir()),
              f"内容不对的文件应当删掉：{text}")

        dest = case("give-up", [1000, 1000, 1000])
        ok, text = fetch(url, dest, tries=3)
        part = dest.with_name("file.bin.part")
        kept = part.stat().st_size if part.exists() else 0
        check(not ok and "失败" in text and not dest.exists() and kept == 3000,
              f"一直断线：应当放弃，留着已经下好的部分：{text}")
        ok, text = fetch(url, dest)
        check(ok and whole(dest) and Server.asked[-1] == "bytes=3000-",
              f"再运行一次应当接着下：{Server.asked}")

        dest = case("missing", [])
        ok, text = fetch(url.replace("/file", "/missing"), dest)
        check(not ok and "404" in text and len(Server.asked) == 1, f"没有这个文件，重试没有用：{Server.asked}")

    server.shutdown()
    for f in failures:
        print("FAIL ", f)
    print(f"FAIL  rv_fetch：{checks} 项检查，{len(failures)} 项不对" if failures
          else f"PASS  rv_fetch：{checks} 项检查（断线、断点、坏文件）")
    return bool(failures)


if __name__ == "__main__":
    sys.exit(main())

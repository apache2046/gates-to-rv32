"""下载一个文件并核对 sha256（setup_riscv.py、setup_linux.py 和 rv_sail.py 共用）。

直连、不走代理；断了可以接着下（.part 文件留着，下次从断点继续）；校验不对就删掉并报错，绝不使用。
"""
from __future__ import annotations

import hashlib
import http.client
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

WAIT = 2                                                         # 第 n 次中断以后等 n × WAIT 秒再试


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while chunk := f.read(1 << 20):
            h.update(chunk)
    return h.hexdigest()


def download(url: str, dest: Path, digest: str, tries: int = 5) -> Path:
    """把 url 存成 dest。已经有一份校验正确的，就不再下载。"""
    if dest.exists() and sha256(dest) == digest:
        print(f"  已有  {dest.name}（sha256 正确）")
        return dest
    dest.parent.mkdir(parents=True, exist_ok=True)
    part = dest.with_name(dest.name + ".part")
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    for attempt in range(1, tries + 1):
        have = part.stat().st_size if part.exists() else 0
        req = urllib.request.Request(url, headers={"Range": f"bytes={have}-"} if have else {})
        try:
            with opener.open(req, timeout=60) as resp:
                resumed = have and resp.status == 206          # 服务器不认 Range 时回 200：从头来
                have = have if resumed else 0
                total = have + int(resp.headers.get("Content-Length") or 0)
                shown = 0.0
                with open(part, "ab" if resumed else "wb") as out:
                    while chunk := resp.read(1 << 18):
                        out.write(chunk)
                        have += len(chunk)
                        if time.time() - shown > (0.5 if sys.stdout.isatty() else 30):
                            shown = time.time()
                            print(f"  下载  {dest.name}  {have / 2**20:.0f} / {total / 2**20:.0f} MB",
                                  flush=True,
                                  end="\r" if sys.stdout.isatty() else "\n")
            if have < total:                       # 连接提前断开时 read() 不报错，只是不再有数据
                raise OSError(f"连接断开，只收到 {have:,} / {total:,} 字节")
            break
        except (OSError, http.client.HTTPException) as e:
            code = e.code if isinstance(e, urllib.error.HTTPError) else 0
            if code == 416:                        # 断点已经在文件末尾：直接去校验
                break
            print(f"\n  第 {attempt} 次中断：{e}")
            if code in (403, 404, 410):            # 服务器明确说不给，再试也一样
                sys.exit(f"下载 {url} 失败：服务器回答 {code}。")
            if attempt == tries:
                sys.exit(f"下载 {url} 失败；重新运行本命令会从断点继续。")
            time.sleep(WAIT * attempt)
    got = sha256(part)
    if got != digest:
        part.unlink()
        sys.exit(f"{dest.name} 的 sha256 不对：\n  得到 {got}\n  应为 {digest}\n已删除，没有使用它。")
    part.replace(dest)
    print(f"  完成  {dest.name}（{dest.stat().st_size:,} 字节，sha256 正确）")
    return dest

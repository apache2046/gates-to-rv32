"""断点续传的下载器：普通文件，或者一个容器镜像。只用标准库，直连，不走代理。

    python3 tools/gds_fetch.py file URL 目标文件 [--sha256 摘要]
    python3 tools/gds_fetch.py image ghcr.io/librelane/librelane:3.1.0 目标.tar [--arch arm64|amd64] [--digest sha256:…]

为什么要自己写：版图工具的镜像里有一层 1.5 GB，网速 2 MB/s 时要下十几分钟。容器工具自己拉镜像时，中途断一次就从头再来
（Apple 的 container 1.7.1 实测断在 980 MB）。这里把文件切成 16 MB 一块，逐块下载、逐块记账，断了只补缺的块；
最后核对 sha256，再把镜像打成一个 tar，交给 docker load / podman load / container image load。
"""
from __future__ import annotations

import hashlib
import json
import os
import sys
import tarfile
import threading
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

CHUNK = 16 << 20
UA = {"User-Agent": "svlab-setup"}
INDEX_TYPES = ("application/vnd.oci.image.index.v1+json", "application/vnd.docker.distribution.manifest.list.v2+json")
MANIFEST_TYPES = ("application/vnd.oci.image.manifest.v1+json", "application/vnd.docker.distribution.manifest.v2+json")


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):            # 自己处理跳转：带着令牌去访问存储服务器会被拒绝
        return None


DIRECT = urllib.request.build_opener(urllib.request.ProxyHandler({}))
STAY = urllib.request.build_opener(urllib.request.ProxyHandler({}), _NoRedirect)


def sha256_of(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        while b := f.read(1 << 22):
            h.update(b)
    return h.hexdigest()


def fetch(locate, dest: Path, size: int, sha256: str = "", jobs: int = 4, label: str = "") -> None:
    """locate() 返回 (网址, 请求头)；每一块都重新问一次，因为签过名的网址会过期。"""
    label = label or dest.name
    if dest.exists() and dest.stat().st_size == size and (not sha256 or sha256_of(dest) == sha256):
        print(f"  已有  {label}（{size / 1e6:.0f} MB，sha256 正确）", flush=True)
        return
    dest.parent.mkdir(parents=True, exist_ok=True)
    part, book = dest.with_name(dest.name + ".part"), dest.with_name(dest.name + ".done")
    n = (size + CHUNK - 1) // CHUNK
    done = set(json.loads(book.read_text())) if part.exists() and book.exists() else set()
    if not part.exists():
        with open(part, "wb") as f:
            f.truncate(size)
    lock = threading.Lock()
    t0, shown = time.time(), [0.0]
    got0 = len(done)
    if done:
        print(f"  续传  {label}：已有 {len(done)}/{n} 块", flush=True)

    def one(k: int) -> None:
        a, b = k * CHUNK, min(size, (k + 1) * CHUNK) - 1
        for attempt in range(12):
            try:
                url, head = locate()
                req = urllib.request.Request(url, headers=UA | head | {"Range": f"bytes={a}-{b}"})
                with DIRECT.open(req, timeout=60) as r:
                    data = r.read()
                if r.status == 200 and len(data) == size:
                    data = data[a: b + 1]            # 服务器不支持分段，给了整个文件
                if len(data) != b - a + 1:
                    raise OSError(f"只收到 {len(data)} 字节")
                break
            except (OSError, urllib.error.URLError) as e:      # 断线、超时、签名过期：等一会儿重试
                if attempt == 11:
                    raise
                if attempt >= 3:
                    print(f"    第 {k} 块第 {attempt + 1} 次失败（{str(e)[:80]}），重试", flush=True)
                time.sleep(min(30, 1 + attempt * 3))
        with lock:
            with open(part, "r+b") as f:
                f.seek(a)
                f.write(data)
            done.add(k)
            book.write_text(json.dumps(sorted(done)))
            now = time.time()
            if now - shown[0] > 20 or len(done) == n:
                shown[0] = now
                sp = (len(done) - got0) * CHUNK / 1e6 / max(0.1, now - t0)
                print(f"  下载  {label}  {len(done) * 100 // n:3d}%  {sp:.1f} MB/s", flush=True)

    with ThreadPoolExecutor(max_workers=jobs) as ex:
        for f in [ex.submit(one, k) for k in range(n) if k not in done]:
            f.result()
    if sha256:
        h = sha256_of(part)
        if h != sha256:
            part.unlink()
            book.unlink(missing_ok=True)
            sys.exit(f"{label} 的 sha256 不对：{h}，已删除，请重跑")
    part.replace(dest)
    book.unlink(missing_ok=True)
    print(f"  完成  {label}：{size / 1e6:.0f} MB，{time.time() - t0:.0f} s" + ("，sha256 正确" if sha256 else ""), flush=True)


def fetch_file(url: str, dest: Path, sha256: str = "", jobs: int = 4) -> None:
    if dest.exists() and sha256 and sha256_of(dest) == sha256:
        print(f"  已有  {dest.name}（sha256 正确）", flush=True)
        return
    for attempt in range(8):                         # 先问长度
        try:
            with DIRECT.open(urllib.request.Request(url, headers=UA | {"Range": "bytes=0-0"}), timeout=60) as r:
                cr = r.headers.get("Content-Range", "")
                size = int(cr.rsplit("/", 1)[1]) if "/" in cr else int(r.headers["Content-Length"])
            break
        except (OSError, urllib.error.URLError):
            if attempt == 7:
                raise
            time.sleep(3 + attempt * 3)
    fetch(lambda: (url, {}), dest, size, sha256, jobs)


# ───────────────────────────────── 容器镜像 ─────────────────────────────────
class Registry:
    """ghcr.io 一类镜像仓库的只读匿名访问。"""

    def __init__(self, ref: str):
        host, rest = ref.split("/", 1)
        self.host, self.ref = host, ref
        self.name, _, self.tag = rest.partition(":")
        self._tok, self._t = "", 0.0

    def token(self) -> str:
        if time.time() - self._t > 240:
            u = f"https://{self.host}/token?scope=repository:{self.name}:pull&service={self.host}"
            for attempt in range(8):
                try:
                    self._tok = json.load(DIRECT.open(urllib.request.Request(u, headers=UA), timeout=60))["token"]
                    break
                except (OSError, urllib.error.URLError):
                    if attempt == 7:
                        raise
                    time.sleep(3 + attempt * 3)
            self._t = time.time()
        return self._tok

    def manifest(self, what: str) -> tuple[dict, bytes, str]:
        head = UA | {"Authorization": f"Bearer {self.token()}", "Accept": ", ".join(INDEX_TYPES + MANIFEST_TYPES)}
        with DIRECT.open(urllib.request.Request(f"https://{self.host}/v2/{self.name}/manifests/{what}", headers=head), timeout=60) as r:
            raw = r.read()
        return json.loads(raw), raw, "sha256:" + hashlib.sha256(raw).hexdigest()

    def locate(self, digest: str):
        """这一层现在的下载网址（仓库会跳转到一个签过名、几分钟后失效的网址）。"""
        req = urllib.request.Request(f"https://{self.host}/v2/{self.name}/blobs/{digest}", headers=UA | {"Authorization": f"Bearer {self.token()}"})
        try:
            with STAY.open(req, timeout=60):
                return req.full_url, {"Authorization": f"Bearer {self.token()}"}      # 没有跳转，直接下载
        except urllib.error.HTTPError as e:
            if e.code in (301, 302, 307, 308):
                return e.headers["Location"], {}
            raise


def fetch_image(ref: str, out: Path, arch: str, digest: str = "", jobs: int = 4) -> str:
    """下载一个镜像并打成 tar（同时带 OCI 和 docker-archive 两种目录）；返回清单的摘要。"""
    reg = Registry(ref)
    idx, raw, dig = reg.manifest(digest or reg.tag)
    if digest and dig != digest:
        sys.exit(f"镜像清单的摘要对不上：{dig}")
    if "manifests" in idx:                           # 多架构：挑出本机的那一份
        m = next((m for m in idx["manifests"] if m["platform"]["architecture"] == arch and m["platform"]["os"] == "linux"), None)
        if m is None:
            sys.exit(f"{ref} 没有 linux/{arch} 的镜像")
        man, raw, dig = reg.manifest(m["digest"])
        if dig != m["digest"]:
            sys.exit(f"linux/{arch} 清单的摘要对不上")
    else:
        man = idx
    blobs = [man["config"]] + man["layers"]
    print(f"镜像 {ref}（linux/{arch}）：{len(man['layers'])} 层，压缩后 {sum(b['size'] for b in blobs) / 1e6:.0f} MB", flush=True)
    work = out.with_name(out.name + ".blobs")
    for b in blobs:
        h = b["digest"].split(":")[1]
        fetch(lambda b=b: reg.locate(b["digest"]), work / h, b["size"], h, jobs, label=h[:12])
    # 打包。一份内容，两套目录：index.json 给 OCI 工具（container、podman），manifest.json 给 docker
    print(f"打包 {out.name} …", flush=True)
    (work / dig.split(":")[1]).write_bytes(raw)
    index = {"schemaVersion": 2, "mediaType": INDEX_TYPES[0], "manifests": [{
        "mediaType": man.get("mediaType", MANIFEST_TYPES[0]), "digest": dig, "size": len(raw),
        "platform": {"architecture": arch, "os": "linux"},
        "annotations": {"io.containerd.image.name": ref, "org.opencontainers.image.ref.name": ref}}]}
    legacy = [{"Config": f"blobs/sha256/{man['config']['digest'].split(':')[1]}", "RepoTags": [ref],
               "Layers": [f"blobs/sha256/{x['digest'].split(':')[1]}" for x in man["layers"]]}]
    part = out.with_name(out.name + ".part")
    with tarfile.open(part, "w") as tar:
        for name, text in (("oci-layout", {"imageLayoutVersion": "1.0.0"}), ("index.json", index), ("manifest.json", legacy)):
            p = work / name
            p.write_text(json.dumps(text))
            tar.add(p, arcname=name)
        for h in sorted(x.name for x in work.iterdir() if len(x.name) == 64):
            tar.add(work / h, arcname=f"blobs/sha256/{h}")
    part.replace(out)
    for p in work.iterdir():
        p.unlink()
    work.rmdir()
    print(f"完成  {out}：{out.stat().st_size / 1e6:.0f} MB", flush=True)
    return dig


def main(argv: list[str]) -> int:
    if len(argv) < 3 or argv[0] not in ("file", "image"):
        print(__doc__)
        return 2

    def opt(name: str, default: str = "") -> str:
        return argv[argv.index(name) + 1] if name in argv else default

    jobs = int(opt("--jobs", "4"))
    if argv[0] == "file":
        fetch_file(argv[1], Path(argv[2]), opt("--sha256"), jobs)
    else:
        arch = opt("--arch", "arm64" if os.uname().machine in ("arm64", "aarch64") else "amd64")
        fetch_image(argv[1], Path(argv[2]), arch, opt("--digest"), jobs)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

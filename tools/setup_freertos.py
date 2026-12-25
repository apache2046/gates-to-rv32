#!/usr/bin/env python3
"""setup_freertos —— 下载 FreeRTOS 内核里用得到的二十来个文件，放进 .tools/freertos/（不到 1.2 MB）。

    python3 tools/setup_freertos.py            下载并校验；已经有了就不再下载
    python3 tools/setup_freertos.py --check    只看装好没有

FreeRTOS 是现在用得最多的小型实时内核之一，许可证是 MIT。这里固定用 V11.3.3 这个版本的那一次提交，每个文件都核对 sha256。
它的源代码不放进课程里：课程自己写的只有配置文件和一个演示程序（soc/kernel/freertos/）。
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from rv_fetch import download, sha256  # noqa: E402

VERSION = "V11.3.3"                                      # 2026-10-30 发布
COMMIT = "89592801dd8b73329a7583719b7e3567b50910e5"
URL = f"https://raw.githubusercontent.com/FreeRTOS/FreeRTOS-Kernel/{COMMIT}/"
HOME = ROOT / ".tools" / "freertos"
PORT = "portable/GCC/RISC-V/"
FILES = {
    "LICENSE.md": "508a77d2e7b51d98adeed32648ad124b7b30241a8e70b2e72c99f92d8e5874d1",
    "tasks.c": "c6a1772899374c392c89435f97d7553fb1456183a5c0bda19ba3cae5ae1c0730",
    "queue.c": "7e718c0367d009cc107575c3e316f7d2fc9cd5041f86959882a4d860d5698de2",
    "list.c": "af003d6aeed5fa895eba0079995d4d7c9e601ea183b85bd399d5c5bc0c48ae5f",
    "include/FreeRTOS.h": "3630cb374cc2be6591cb9b878be5c794baddebfdea0117424486a5c12e9e4be3",
    "include/projdefs.h": "0a13252e22a6c1a9ed3f8f12da723a1369e1a61067b63d78f1c9c3b32d8acea9",
    "include/portable.h": "9732fbd916b6cbc72bb29907d89171be220fa52cd89ea539a598fdf54de4fb3c",
    "include/deprecated_definitions.h": "4198a19a552918e575f95331d91066b5ee4c90c7ba17e52fd0c834ff10f29107",
    "include/mpu_wrappers.h": "1b0f461b393f5bd5f5fbe88fc569f85de04aa056645a31db77cc6cd7c0315845",
    "include/task.h": "9af0154ac271c9fe2bd167c4ff42b23f411205c9d3744640020e43bdd3d3475a",
    "include/list.h": "3b9dd83d3a3ae38b3a4ac4a484a6018339a3ddf121f1a40156e8c2592af36a7b",
    "include/queue.h": "3a9553c1af5197fb577c1197e56f8d9a444f97f2b3a569385996a6ac5596506b",
    "include/semphr.h": "439d0afa889bf4f4d79e40b4869d70adf8ab4243baafe1dcd75a6725380ce2a6",
    "include/timers.h": "57d9042218fbeda9cdc6ae83e7984c23158f05d54d9f0ed2505fc19bacaaad17",
    "include/stack_macros.h": "70deccf87a25b87f8e1162aa18a08ae61d54284a0cc996797f201beaa275fe66",
    PORT + "port.c": "e2575223600abf77e9acaed7b543e34d198dd3d32c69952800c24a31c92919ed",
    PORT + "portASM.S": "c070a67898c621f2534444f044c3691f9fc1d54511f99ca15b73848c1e06e623",
    PORT + "portContext.h": "a064ae7255bcd53ea276f1d2eee1c5b7c7d94ca46320e81a30729d78481b9dca",
    PORT + "portmacro.h": "7d7b175da23a48c175d8cb2c61b9ecbfb79c6bb005f0192f928eaffd5ab19ac4",
    PORT + "chip_specific_extensions/RISCV_MTIME_CLINT_no_extensions/freertos_risc_v_chip_specific_extensions.h":
        "a0c5e365ead1135d543a4d95b4e9186959556cb322a72eb00b2e8371faefbdb4",
}


def installed() -> bool:
    return all((HOME / f).exists() and sha256(HOME / f) == digest for f, digest in FILES.items())


def main(check: bool = False) -> int:
    if installed():
        print(f"  已有  FreeRTOS {VERSION}：{HOME.relative_to(ROOT)}")
        return 0
    if check:
        print(f"  要下载  FreeRTOS {VERSION}，{len(FILES)} 个文件，来自 {URL}")
        return 1
    for name, digest in FILES.items():
        download(URL + name, HOME / name, digest)
    (HOME / "SOURCE.txt").write_text(f"FreeRTOS Kernel {VERSION}，MIT 许可证（LICENSE.md）\n来自 {URL}\n由 tools/setup_freertos.py 下载，没有改动\n",
                                     encoding="utf-8")
    print(f"  完成  FreeRTOS {VERSION}：{HOME.relative_to(ROOT)}，{len(FILES)} 个文件")
    return 0


if __name__ == "__main__":
    if "-h" in sys.argv or "--help" in sys.argv:
        print(__doc__)
        sys.exit(0)
    sys.exit(main("--check" in sys.argv))

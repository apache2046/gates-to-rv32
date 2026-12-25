"""rv_devices —— 模拟器 rvsim 的设备：关机口、定时器 CLINT、中断控制器 PLIC、串口。

地址和 QEMU 的 virt 机器相同；两种地图（small、platform）的设备地址一样，只有 RAM 的位置不同：
    0x0010_0000  关机口   写 0x5555 正常结束；写 (代码 << 16) | 0x3333 带着错误代码结束
    0x0200_0000  CLINT    msip 在 +0，mtimecmp 在 +0x4000，mtime 在 +0xBFF8（后两个是 64 位）
    0x0C00_0000  PLIC     优先级 +4×n，pending +0x1000，enable +0x2000，门槛 +0x20_0000，claim +0x20_0004
    0x1000_0000  串口     16550：+0 收发数据，+1 中断使能，+5 状态（位 0 = 有输入，位 5 = 可以发）
除了串口，寄存器都是 32 位的，请用 lw / sw 访问。
"""
from __future__ import annotations

FINISHER, CLINT, PLIC, UART = 0x0010_0000, 0x0200_0000, 0x0C00_0000, 0x1000_0000
RANGES = [(FINISHER, 0x1000), (CLINT, 0x1_0000), (PLIC, 0x40_0000), (UART, 0x100)]
MSIP, MTIP, MEIP = 1 << 3, 1 << 7, 1 << 11                 # 三根中断线在 mip / mie 里的位置
UART_SOURCE = 10                                           # 串口是 PLIC 的第 10 号中断源


def half(value: int, addr: int) -> int:
    """64 位寄存器的低半或高半（看地址的位 2）。"""
    return value >> (32 if addr & 4 else 0) & 0xFFFF_FFFF


def with_half(old: int, addr: int, word: int) -> int:
    return old & 0xFFFF_FFFF | word << 32 if addr & 4 else old & ~0xFFFF_FFFF | word


class Devices:
    def __init__(self) -> None:
        self.mtime, self.mtimecmp, self.msip = 0, (1 << 64) - 1, 0
        self.priority, self.enable, self.claimed, self.threshold = [0] * 32, 0, 0, 0
        self.tx, self.rx = bytearray(), bytearray()        # 程序发出的全部字节；等着程序来读的输入
        self.uart = [0] * 8                                # 写进串口各寄存器的值
        self.divisor = [0, 0]
        self.tx_event = False                              # “发送寄存器空了”这个中断还没有被读走
        self.exit_code: int | None = None                  # 程序写了关机口之后不再是 None

    @staticmethod
    def owns(addr: int) -> bool:
        return any(base <= addr < base + size for base, size in RANGES)

    # ---- 中断线
    def uart_cause(self) -> int:
        """串口此刻为什么请求中断：4 = 有输入，2 = 发送寄存器空，1 = 没有请求。"""
        if self.uart[1] & 1 and self.rx:
            return 4
        return 2 if self.uart[1] & 2 and self.tx_event else 1

    def best_source(self) -> int:
        """PLIC：该先处理的中断源（优先级最高；一样高时号小的优先），没有就是 0。"""
        best, level = 0, self.threshold
        pending = (1 << UART_SOURCE if self.uart_cause() != 1 else 0) & ~self.claimed & self.enable
        for source in range(1, 32):
            if pending >> source & 1 and self.priority[source] > level:
                best, level = source, self.priority[source]
        return best

    @property
    def mip(self) -> int:
        return ((MSIP if self.msip else 0) | (MTIP if self.mtime >= self.mtimecmp else 0)
                | (MEIP if self.best_source() else 0))

    # ---- 读写
    def read(self, addr: int) -> int:
        if addr >= UART:
            return self._uart_read(addr - UART) if addr < UART + 8 else 0
        return self._read_word(addr & ~3) >> 8 * (addr & 3)

    def _read_word(self, addr: int) -> int:
        if addr == CLINT:
            return self.msip
        if addr & ~7 == CLINT + 0x4000:
            return half(self.mtimecmp, addr)
        if addr & ~7 == CLINT + 0xBFF8:
            return half(self.mtime, addr)
        if PLIC <= addr < PLIC + 4 * 32:
            return self.priority[(addr - PLIC) // 4]
        if addr == PLIC + 0x1000:
            return (1 << UART_SOURCE if self.uart_cause() != 1 else 0) & ~self.claimed
        if addr == PLIC + 0x2000:
            return self.enable
        if addr == PLIC + 0x20_0000:
            return self.threshold
        if addr == PLIC + 0x20_0004:                       # claim：读出中断源的号；写回这个号之前它不再请求
            source = self.best_source()
            self.claimed |= 1 << source if source else 0
            return source
        return 0

    def write(self, addr: int, size: int, value: int) -> None:
        if addr >= UART:
            if addr < UART + 8:
                self._uart_write(addr - UART, value & 0xFF)
        elif size != 4:
            return
        elif addr == FINISHER:
            if value & 0xFFFF in (0x5555, 0x7777):
                self.exit_code = 0
            elif value & 0xFFFF == 0x3333:
                self.exit_code = value >> 16 or 1
        elif addr == CLINT:
            self.msip = value & 1
        elif addr & ~7 == CLINT + 0x4000:
            self.mtimecmp = with_half(self.mtimecmp, addr, value)
        elif addr & ~7 == CLINT + 0xBFF8:
            self.mtime = with_half(self.mtime, addr, value)
        elif PLIC < addr < PLIC + 4 * 32:
            self.priority[(addr - PLIC) // 4] = value & 7
        elif addr == PLIC + 0x2000:
            self.enable = value & ~1
        elif addr == PLIC + 0x20_0000:
            self.threshold = value & 7
        elif addr == PLIC + 0x20_0004 and value < 32:
            self.claimed &= ~(1 << value)

    def _uart_read(self, reg: int) -> int:
        if self.uart[3] & 0x80 and reg <= 1:               # LCR 的最高位是 1 时，0、1 号是波特率分频系数
            return self.divisor[reg]
        if reg == 0:
            return self.rx.pop(0) if self.rx else 0
        if reg == 2:
            cause = self.uart_cause()
            if cause == 2:
                self.tx_event = False                      # 读走原因，“发送空”就清掉了
            return cause | (0xC0 if self.uart[2] & 1 else 0)
        return {5: 0x60 | bool(self.rx), 6: 0xB0}.get(reg, self.uart[reg])

    def _uart_write(self, reg: int, value: int) -> None:
        if self.uart[3] & 0x80 and reg <= 1:
            self.divisor[reg] = value
        elif reg == 0:
            self.tx.append(value)
            self.tx_event = True
        else:
            if reg == 1 and value & 2 and not self.uart[1] & 2:
                self.tx_event = True                       # 刚打开发送中断：立刻请求一次
            self.uart[reg] = value

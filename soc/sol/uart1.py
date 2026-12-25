"""练习 uart1 的参考答案：在 rtl/soc_top.sv 的一份拷贝里改几处，写到 build/uart1/soc_top.sv。"""
from pathlib import Path

SOC = Path(__file__).resolve().parents[1]
text = (SOC / "rtl/soc_top.sv").read_text(encoding="utf-8")
BASE = "P_BASE /* verilator public_flat_rd */ = {\n"
MASK = "P_MASK /* verilator public_flat_rd */ = {\n"
IRQ = "        irq_src[10] = irq_uart;\n"
EDITS = [
    # 1. 给它一个编号，外设的个数加 1
    ("P_ROM = 11, NP = 12;", "P_ROM = 11, P_UART1 = 12, NP = 13;"),
    # 2. 地址表：编号最大的一项写在最前面
    (BASE, BASE + "        32'h1008_0000,      // 12 UART1\n"),
    (MASK, MASK + "        32'hffff_f000,\n"),
    # 3. 中断线
    (IRQ, IRQ + "        irq_src[11] = irq_uart1;\n"),
    # 4. 例化。引脚先不接：rx 接空闲时的高电平
    ("    gpio u_gpio (\n", """    logic irq_uart1, uart1_tx;
    uart16550 #(.DIV_RESET(UART_DIV)) u_uart1 (
        .clk, .rst(sys_rst),
        .psel(psel[P_UART1]), .penable, .pwrite, .paddr, .pwdata, .pstrb,
        .prdata(prdata[P_UART1]), .pready(pready[P_UART1]), .pslverr(pslverr[P_UART1]),
        .rx(1'b1), .tx(uart1_tx), .irq(irq_uart1)
    );
    gpio u_gpio (\n"""),
]
for old, new in EDITS:
    if text.count(old) != 1:
        raise SystemExit(f"soc_top.sv 变了，找不到要改的地方：{old!r}")
    text = text.replace(old, new)
out = SOC / "build/uart1/soc_top.sv"
out.parent.mkdir(parents=True, exist_ok=True)
out.write_text(text, encoding="utf-8")

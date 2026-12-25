// 测试台用的 SPI flash，模式 0，只读：认得 9f（JEDEC ID）、03（READ）、0b（FAST READ，地址之后空一个字节）。
// 它比真的芯片更挑剔，违反时序就报错停下：
//   · SCK 上升沿前 2 ns 到后 3 ns 之间，mosi 不许变        · 片选至少要高 50 ns，才算结束了上一条命令
//   · 输出在 SCK 下降沿之后 6 ns 才换好，换的过程中是 x      · 没有被选中、或者还没有轮到它说话时，miso 悬空（z）
`timescale 1ns/1ps
module flash_model #(
    parameter int BYTES = 65536                          // 2 的幂；更高的地址绕回来
) (
    input  logic cs_n,
    input  logic sck,
    input  logic mosi,
    output wire  miso
);
    localparam realtime SETUP = 2.0, HOLD = 3.0, VALID = 6.0, DESELECT = 50.0;
    localparam logic [23:0] JEDEC = 24'hef_40_18;        // 厂商 ef（Winbond），类型 40，容量 2^18h = 16 MiB

    logic [7:0]  mem [0:BYTES-1];
    logic [7:0]  op, sh;
    logic [23:0] addr;
    logic        bit_out = 1'bz;
    int          n = 0;                                  // 片选变低之后，已经收到几位
    int          commands = 0;                           // 一共收到几条命令
    realtime     t_mosi = 0, t_rise = 0, t_high = -1000;
    assign miso = cs_n ? 1'bz : bit_out;

    always @(mosi) begin
        t_mosi = $realtime;
        if (!cs_n && n > 0 && t_mosi - t_rise < HOLD) $fatal(1, "FAIL  flash：%0t，SCK 刚升起来，mosi 就变了", $realtime);
    end

    // 这一位该送什么；还没有轮到 flash 说话就是 z
    function automatic logic next_bit();
        int k;                                           // 数据的第几位（从 0 数）
        k = n - (op == 8'h9f ? 8 : op == 8'h0b ? 40 : 32);
        if (n < 8 || k < 0)          next_bit = 1'bz;
        else if (op == 8'h9f)        next_bit = JEDEC[23 - (k % 24)];
        else                         next_bit = mem[(int'(addr) + k / 8) % BYTES][7 - (k % 8)];
    endfunction

    always @(posedge sck) if (!cs_n) begin
        t_rise = $realtime;
        if (t_rise - t_mosi < SETUP) $fatal(1, "FAIL  flash：%0t，SCK 升起来的时候，mosi 还没有稳定", $realtime);
        sh = {sh[6:0], mosi};
        n++;
        if (n == 8) begin
            op = sh;
            commands++;
            if (op != 8'h9f && op != 8'h03 && op != 8'h0b) $display("flash：不认识的命令 %h", op);
        end
        if (n > 8 && n <= 32) addr = {addr[22:0], mosi};
    end
    always @(negedge sck) if (!cs_n) begin
        if (n >= 8 && (op == 8'h9f || op == 8'h03 || op == 8'h0b)) begin
            bit_out = 1'bx;
            bit_out <= #(VALID) next_bit();
        end
    end
    always @(posedge cs_n) begin t_high = $realtime; bit_out <= 1'bz; end
    always @(negedge cs_n) begin
        if ($realtime - t_high < DESELECT) $fatal(1, "FAIL  flash：%0t，片选只高了 %0t，上一条命令还没有结束", $realtime, $realtime - t_high);
        if (sck !== 1'b0) $fatal(1, "FAIL  flash：选中的时候 SCK 不是 0");
        n = 0;
    end
endmodule

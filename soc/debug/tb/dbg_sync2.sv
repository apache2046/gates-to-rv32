// 测试台用，顶替 rtl/dbg_sync2.sv：会抛硬币的两级同步器。
// d 要是在时钟沿前后 0.2 ns 里变过，第一级采到新值还是旧值由硬币决定；真的触发器在这种时候也是这样。
`timescale 1ns/1ps
module dbg_sync2 (
    input  logic clk,
    input  logic d,
    output logic q
);
    localparam realtime WINDOW = 0.2;
    logic    m;
    realtime changed = 0;
    int      seed = 77;

    always @(d) changed = $realtime;
    always @(posedge clk) begin
        q <= m;
        if ($realtime - changed < WINDOW) m <= ($random(seed) & 1) != 0 ? d : ~d;       // d 刚刚变过：新值和旧值各一半机会
        else                              m <= d;
    end
endmodule

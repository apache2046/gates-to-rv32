// 两个乘积各寄存一次，再加起来。再普通不过的写法，三个系列的仿真都对
module sop (
    input  logic               clk,
    input  logic signed [15:0] a, b, c, d,
    output logic signed [31:0] y
);
`ifdef KEEP
    (* keep *) logic signed [31:0] p, q;        // 不许综合器把这两排触发器并进乘法块
`else
    logic signed [31:0] p, q;
`endif
    always_ff @(posedge clk) begin
        p <= a * b;
        q <= c * d;
        y <= p + q;
    end
endmodule

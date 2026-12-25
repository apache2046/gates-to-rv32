// 16 位乘法切成三段
module cut3 (
    input  logic        clk,
    input  logic [15:0] a,
    input  logic [15:0] b,
    output logic [31:0] p
);
    logic [15:0] a_q, b_q;
    logic [19:0] p0, p1, p2, p3;            // 16 位 × 4 位 = 20 位
    logic [23:0] lo, hi;                    // 两个部分积错开 4 位相加，还是 16 × 8 的结果，24 位

    always_ff @(posedge clk) begin
        a_q <= a;
        b_q <= b;

        p0  <= a_q * b_q[3:0];              // 第一段：四个小乘法同时做
        p1  <= a_q * b_q[7:4];
        p2  <= a_q * b_q[11:8];
        p3  <= a_q * b_q[15:12];

        lo  <= {4'd0, p0} + {p1, 4'd0};     // 第二段：两两相加，高的那个错开 4 位
        hi  <= {4'd0, p2} + {p3, 4'd0};

        p   <= {8'd0, lo} + {hi, 8'd0};     // 第三段：错开 8 位再加
    end
endmodule

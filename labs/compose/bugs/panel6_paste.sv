// 灯控器，第一版改成六路（另一个人改的）
module panel #(
    parameter CLK_HZ  = 25000000,
    parameter BAUD    = 115200,
    parameter TICK_HZ = 64
) (
    input  logic       clk,
    input  logic       rst,
    input  logic       rx,
    output logic       tx,
    output logic [5:0] lamp
);
    localparam CPB = CLK_HZ / BAUD;
    localparam TK  = CLK_HZ / TICK_HZ;

    logic        v1, r1, e1, e2, v2, r2, v3, r3, v4, r4;
    logic [7:0]  d1, d4, t, w, o, k;
    logic [15:0] d2, d3;
    logic        f;
    logic [1:0]  s;
    logic [31:0] n;
    logic        tk;

    uart_rx #(CPB)   a (clk, rst, rx, v1, d1, r1, e1, e2);
    fifo    #(16, 8) b (clk, rst, v2, r2, d2, v3, r3, d3);
    uart_tx #(CPB)   c (clk, rst, v4, d4, r4, tx);

    // 两个字节拼成一条命令
    assign r1 = !f || r2;
    assign v2 = f && v1;
    assign d2 = {t, d1};
    always_ff @(posedge clk) begin
        if (rst || e1 || e2) f <= 0;
        else if (v1 && r1) begin
            f <= !f;
            if (!f) t <= d1;
        end
    end

    // 节拍
    assign tk = (n == TK - 1);
    always_ff @(posedge clk) begin
        if (rst || tk) n <= 0;
        else           n <= n + 1;
    end

    // 执行命令
    logic [1:0] m0, m1, m2, m3, m4, m5;
    logic [7:0] l0, l1, l2, l3, l4, l5;
    logic [7:0] p0, p1, p2, p3, p4, p5;

    assign r3 = (s == 0);
    assign v4 = (s == 2) || (s == 3);
    assign d4 = (s == 2) ? k : o;

    always_ff @(posedge clk) begin
        if (rst) begin
            s <= 0; w <= 0; o <= 0; k <= 0;
            m0 <= 0; m1 <= 0; m2 <= 0; m3 <= 0; m4 <= 0; m5 <= 0;
            l0 <= 0; l1 <= 0; l2 <= 0; l3 <= 0; l4 <= 0; l5 <= 0;
            p0 <= 0; p1 <= 0; p2 <= 0; p3 <= 0; p4 <= 0; p5 <= 0;
        end else begin
            case (s)
                0: if (v3) begin
                    s <= 2;
                    k <= 8'h06;
                    o <= 0;
                    case (d3[15:14])
                        0: case (d3[13:8])
                            6'h00: o <= m0;
                            6'h01: o <= m1;
                            6'h02: o <= m2;
                            6'h03: o <= m3;
                            6'h04: o <= m4;
                            6'h05: o <= m5;
                            6'h10: o <= l0;
                            6'h11: o <= l1;
                            6'h12: o <= l2;
                            6'h13: o <= l3;
                            6'h14: o <= l4;
                            6'h15: o <= l5;
                            6'h20: o <= p0;
                            6'h21: o <= p1;
                            6'h22: o <= p2;
                            6'h23: o <= p3;
                            6'h24: o <= p4;
                            6'h25: o <= p5;
                            default: k <= 8'h15;
                        endcase
                        1: case (d3[13:8])
                            6'h00: m0 <= d3[7:0];
                            6'h01: m1 <= d3[7:0];
                            6'h02: m2 <= d3[7:0];
                            6'h03: m3 <= d3[7:0];
                            6'h04: m4 <= d3[7:0];
                            6'h05: m5 <= d3[7:0];
                            6'h10: l0 <= d3[7:0];
                            6'h11: l1 <= d3[7:0];
                            6'h12: l2 <= d3[7:0];
                            6'h13: l3 <= d3[7:0];
                            6'h14: l4 <= d3[7:0];
                            6'h15: l5 <= d3[7:0];
                            6'h20: p0 <= d3[7:0];
                            6'h21: p1 <= d3[7:0];
                            6'h22: p2 <= d3[7:0];
                            6'h23: p3 <= d3[7:0];
                            6'h24: p4 <= d3[7:0];
                            6'h25: p5 <= d3[7:0];
                            default: k <= 8'h15;
                        endcase
                        2: if (d3[7:0] != 0) begin
                            w <= d3[7:0];
                            s <= 1;
                        end
                        default: k <= 8'h15;
                    endcase
                end
                1: if (tk) begin
                    w <= w - 1;
                    if (w == 1) s <= 2;
                end
                2: if (r4) s <= 3;
                3: if (r4) s <= 0;
            endcase
        end
    end

    // 灯 0
    logic [7:0] c0, b0;
    logic       q0;
    always_ff @(posedge clk) begin
        if (rst) begin
            c0 <= 0; b0 <= 0; q0 <= 0; lamp[0] <= 0;
        end else begin
            c0 <= c0 + 1;
            if (m0 != 3) begin
                b0 <= 0; q0 <= 0;
            end else if (tk) begin
                b0 <= (b0 >= p0) ? 0 : b0 + 1;
                if (b0 >= p0) q0 <= !q0;
            end
            case (m0)
                0: lamp[0] <= 0;
                1: lamp[0] <= 1;
                2: lamp[0] <= (c0 < l0);
                3: lamp[0] <= q0;
            endcase
        end
    end

    // 灯 1
    logic [7:0] c1, b1;
    logic       q1;
    always_ff @(posedge clk) begin
        if (rst) begin
            c1 <= 0; b1 <= 0; q1 <= 0; lamp[1] <= 0;
        end else begin
            c1 <= c1 + 1;
            if (m1 != 3) begin
                b1 <= 0; q1 <= 0;
            end else if (tk) begin
                b1 <= (b1 >= p1) ? 0 : b1 + 1;
                if (b1 >= p1) q1 <= !q1;
            end
            case (m1)
                0: lamp[1] <= 0;
                1: lamp[1] <= 1;
                2: lamp[1] <= (c1 < l1);
                3: lamp[1] <= q1;
            endcase
        end
    end

    // 灯 2
    logic [7:0] c2, b2;
    logic       q2;
    always_ff @(posedge clk) begin
        if (rst) begin
            c2 <= 0; b2 <= 0; q2 <= 0; lamp[2] <= 0;
        end else begin
            c2 <= c2 + 1;
            if (m2 != 3) begin
                b2 <= 0; q2 <= 0;
            end else if (tk) begin
                b2 <= (b2 >= p2) ? 0 : b2 + 1;
                if (b2 >= p2) q2 <= !q2;
            end
            case (m2)
                0: lamp[2] <= 0;
                1: lamp[2] <= 1;
                2: lamp[2] <= (c2 < l2);
                3: lamp[2] <= q2;
            endcase
        end
    end

    // 灯 3
    logic [7:0] c3, b3;
    logic       q3;
    always_ff @(posedge clk) begin
        if (rst) begin
            c3 <= 0; b3 <= 0; q3 <= 0; lamp[3] <= 0;
        end else begin
            c3 <= c3 + 1;
            if (m3 != 3) begin
                b3 <= 0; q3 <= 0;
            end else if (tk) begin
                b3 <= (b3 >= p3) ? 0 : b3 + 1;
                if (b3 >= p3) q3 <= !q3;
            end
            case (m3)
                0: lamp[3] <= 0;
                1: lamp[3] <= 1;
                2: lamp[3] <= (c3 < l3);
                3: lamp[3] <= q3;
            endcase
        end
    end

    // 灯 4
    logic [7:0] c4, b4;
    logic       q4;
    always_ff @(posedge clk) begin
        if (rst) begin
            c4 <= 0; b4 <= 0; q4 <= 0; lamp[4] <= 0;
        end else begin
            c4 <= c4 + 1;
            if (m4 != 3) begin
                b4 <= 0; q4 <= 0;
            end else if (tk) begin
                b4 <= (b4 >= p4) ? 0 : b4 + 1;
                if (b4 >= p4) q4 <= !q4;
            end
            case (m4)
                0: lamp[4] <= 0;
                1: lamp[4] <= 1;
                2: lamp[4] <= (c4 < l4);
                3: lamp[4] <= q4;
            endcase
        end
    end

    // 灯 5
    logic [7:0] c5, b5;
    logic       q5;
    always_ff @(posedge clk) begin
        if (rst) begin
            c5 <= 0; b5 <= 0; q5 <= 0; lamp[5] <= 0;
        end else begin
            c5 <= c5 + 1;
            if (m5 != 3) begin
                b5 <= 0; q5 <= 0;
            end else if (tk) begin
                b5 <= (b5 >= p5) ? 0 : b5 + 1;
                if (b5 >= p5) q5 <= !q5;
            end
            case (m5)
                0: lamp[5] <= 0;
                1: lamp[5] <= 1;
                2: lamp[5] <= (c5 < l4);
                3: lamp[5] <= q5;
            endcase
        end
    end
endmodule

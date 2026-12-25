// 把一个按键变成“按了一下”的脉冲，三步：同步、消抖、取上升沿
module button #(
    parameter int STABLE = 16
) (
    input  logic clk,
    input  logic rst,
    input  logic btn_raw,
    output logic btn,
    output logic press,
    output logic press_naive
);
    logic s1, s2;
    always_ff @(posedge clk) begin
        s1 <= btn_raw;
        s2 <= s1;
    end

    logic [$clog2(STABLE)-1:0] cnt;
    always_ff @(posedge clk) begin
        if (rst) begin
            btn <= 1'b0;
            cnt <= '0;
        end else if (s2 != btn) begin
            if (cnt == $clog2(STABLE)'(STABLE - 1)) begin
                btn <= s2;
                cnt <= '0;
            end else begin
                cnt <= cnt + 1'b1;
            end
        end
    end

    logic btn_q, s2_q;
    always_ff @(posedge clk) begin
        if (rst) begin
            btn_q <= 1'b0;
            s2_q  <= 1'b0;
        end else begin
            btn_q <= btn;
            s2_q  <= s2;
        end
    end
    assign press       = btn && !btn_q;
    assign press_naive = s2 && !s2_q;
endmodule

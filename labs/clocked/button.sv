// 把一个按键变成“按了一下”的脉冲，三步：同步、消抖、取上升沿。
// STABLE：按键的电平要连续这么多个周期不变，才算数
module button #(
    parameter int STABLE = 16
) (
    input  logic clk,
    input  logic rst,
    input  logic btn_raw,       // 直接来自按键：和时钟无关，按下、松开时还会抖几下
    output logic btn,           // 干净的电平：按着是 1
    output logic press,         // 每按一次，一个周期宽的脉冲
    output logic press_naive    // 对比用：不消抖，同步之后直接取上升沿
);
    // ① 同步：外面来的信号先过两只触发器，后面的逻辑只用 s2
    logic s1, s2;
    always_ff @(posedge clk) begin
        s1 <= btn_raw;
        s2 <= s1;
    end

    // ② 消抖：s2 和 btn 不一样时开始数，连续 STABLE 个周期都不一样才认；中途变回去就从头数
    logic [$clog2(STABLE)-1:0] cnt;
    always_ff @(posedge clk) begin
        if (rst) begin
            btn <= 1'b0;
            cnt <= '0;
        end else if (s2 == btn) begin
            cnt <= '0;
        end else if (cnt == $clog2(STABLE)'(STABLE - 1)) begin
            btn <= s2;
            cnt <= '0;
        end else begin
            cnt <= cnt + 1'b1;
        end
    end

    // ③ 取上升沿：这个周期是 1，上个周期是 0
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

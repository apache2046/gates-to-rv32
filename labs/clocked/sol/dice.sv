// 电子骰子。按住按钮，face 飞快地 1、2、… 6、1、2 …；松开就停在那里
module dice (
    input  logic       clk,
    input  logic       rst,
    input  logic       btn,        // 来自外面的按钮，和 clk 无关（假设它不抖）
    output logic [2:0] face
);
    // 同步：先过两只触发器，后面只用 s2
    logic s1, s2;
    always_ff @(posedge clk) begin
        s1 <= btn;                 // 用 = 的话，s1 和 s2 会变成同一只触发器
        s2 <= s1;
    end

    always_ff @(posedge clk) begin
        if (rst)     face <= 3'd1; // 骰子没有 0 点
        else if (s2) face <= (face == 3'd6) ? 3'd1 : face + 3'd1;
    end
endmodule

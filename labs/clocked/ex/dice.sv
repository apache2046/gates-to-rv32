// 练习 dice：电子骰子。按住按钮，face 飞快地 1、2、… 6、1、2 …；松开就停在那里。
// 这份代码里有三处错，找出来改好。端口不要动
module dice (
    input  logic       clk,
    input  logic       rst,
    input  logic       btn,        // 来自外面的按钮，和 clk 无关（假设它不抖）
    output logic [2:0] face
);
    // 同步：先过两只触发器，后面只用 s2
    logic s1, s2;
    always_ff @(posedge clk) begin
        s1 = btn;
        s2 = s1;
    end

    always_ff @(posedge clk) begin
        if (rst)     face <= '0;
        else if (s2) face <= (face == 3'd7) ? 3'd1 : face + 3'd1;
    end
endmodule

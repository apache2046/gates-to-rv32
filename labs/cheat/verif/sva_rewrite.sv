// 这一版 Verilator 收下却算错的 14 种断言，每种换一个说法。模块名去掉 w_，就是 labs/sv_features/sva_forms.txt 里那一行的名字。
// 裁判是 rewrites.py：几千段随机波形，每一段第一次报告的周期都要和参考模型相同。
`define SVA default clocking @(posedge clk); endclocking default disable iff (rst);

// [ante_range] 拆成长度固定的几条
module w_ante_range (input logic clk, rst, a, b, c, d);
    `SVA
    assert property (a ##1 b |-> c);
    assert property (a ##2 b |-> c);
    assert property (a ##3 b |-> c);
endmodule

// [ante_range_next] 同上
module w_ante_range_next (input logic clk, rst, a, b, c, d);
    `SVA
    assert property (a ##1 b |=> c);
    assert property (a ##2 b |=> c);
endmodule

// [first_match] 把“前面没有出现过”也写进前件
module w_first_match (input logic clk, rst, a, b, c, d);
    `SVA
    assert property (a ##1 b |-> c);
    assert property (a ##1 !b ##1 b |-> c);
    assert property (a ##1 !b ##1 !b ##1 b |-> c);
endmodule

// [repeat_range] 下限和上限各写一条
module w_repeat_range (input logic clk, rst, a, b, c, d);
    `SVA
    assert property ($rose(a) |=> a);           // 至少 2 个周期
    assert property ($rose(a) |-> ##[2:3] !a);  // 最多 3 个周期
endmodule

// [goto_same] 用一个寄存器记着“还在等 b”
module w_goto_same (input logic clk, rst, a, b, c, d);
    `SVA
    logic waiting;
    always_ff @(posedge clk) waiting <= !rst && (a || waiting) && !b;
    assert property ((a || waiting) && b |=> c);
endmodule

// [goto_next] 同上；a 的那个周期不算，从下一个周期等起
module w_goto_next (input logic clk, rst, a, b, c, d);
    `SVA
    logic waiting;
    always_ff @(posedge clk) waiting <= !rst && (a || (waiting && !b));
    assert property (waiting && b |=> c);
endmodule

// [goto2] 两个寄存器：还差两个、还差一个
module w_goto2 (input logic clk, rst, a, b, c, d);
    `SVA
    logic need2, need1;
    always_ff @(posedge clk) begin
        need2 <= !rst && (a || (need2 && !b));
        need1 <= !rst && ((need2 && b) || (need1 && !b));
    end
    assert property (need1 && b |=> c);
endmodule

// [goto_ante] 和 a |=> b[->1] ##1 c 是同一条规矩
module w_goto_ante (input logic clk, rst, a, b, c, d);
    `SVA
    logic waiting;
    always_ff @(posedge clk) waiting <= !rst && (a || (waiting && !b));
    assert property (waiting && b |=> c);
endmodule

// [not3] 前两步放到前件里，“不许”只管最后一步
module w_not3 (input logic clk, rst, a, b, c, d);
    `SVA
    assert property (a ##1 b |=> !c);
endmodule

// [or_equal] 按第一步走了哪条路分开说
module w_or_equal (input logic clk, rst, a, b, c, d);
    `SVA
    assert property (a |=> b || c);
    assert property (a ##1 b && !c |=> c);
    assert property (a ##1 !b && c |=> b);
    assert property (a ##1 b && c |=> b || c);
endmodule

// [or_unequal] 第一条路没走通，才要求第二条
module w_or_unequal (input logic clk, rst, a, b, c, d);
    `SVA
    assert property (a ##1 !b |-> ##2 c);
endmodule

// [and_equal] 两个都要成立，就写成两条
module w_and_equal (input logic clk, rst, a, b, c, d);
    `SVA
    assert property (a |=> b ##1 c);
    assert property (a |=> d ##1 b);
endmodule

// [and_unequal] 同上
module w_and_unequal (input logic clk, rst, a, b, c, d);
    `SVA
    assert property (a |-> ##1 b);
    assert property (a |-> ##3 c);
endmodule

// [throughout_goto] “一直保持到 b 出现”就是 until_with
module w_throughout_goto (input logic clk, rst, a, b, c, d);
    `SVA
    assert property ($rose(a) |-> a until_with b);
endmodule

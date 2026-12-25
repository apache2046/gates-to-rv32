// 命中就加 a，没命中就加 b。命中与否要比完 32 位才知道，是最晚到的信号。三个模块功能完全相同：

// 先选再加：加法要等比较的结果
module sel_add (
    input  logic        clk,
    input  logic [31:0] key, tag, a, b, c,
    output logic [31:0] y
);
    logic [31:0] key_q, tag_q, a_q, b_q, c_q;
    always_ff @(posedge clk) {key_q, tag_q, a_q, b_q, c_q} <= {key, tag, a, b, c};
    always_ff @(posedge clk) y <= ((key_q == tag_q) ? a_q : b_q) + c_q;
endmodule

// 先加再选：两种情形都先算好，最晚到的信号只管最后那一选
module add_sel (
    input  logic        clk,
    input  logic [31:0] key, tag, a, b, c,
    output logic [31:0] y
);
    logic [31:0] key_q, tag_q, a_q, b_q, c_q, sum_a, sum_b;
    always_ff @(posedge clk) {key_q, tag_q, a_q, b_q, c_q} <= {key, tag, a, b, c};
    assign sum_a = a_q + c_q;
    assign sum_b = b_q + c_q;
    always_ff @(posedge clk) y <= (key_q == tag_q) ? sum_a : sum_b;
endmodule

// 还是先加再选，再告诉综合器：这两个和要留着，不许合并
module add_sel_keep (
    input  logic        clk,
    input  logic [31:0] key, tag, a, b, c,
    output logic [31:0] y
);
    logic [31:0] key_q, tag_q, a_q, b_q, c_q;
    (* keep *) logic [31:0] sum_a, sum_b;
    always_ff @(posedge clk) {key_q, tag_q, a_q, b_q, c_q} <= {key, tag, a, b, c};
    assign sum_a = a_q + c_q;
    assign sum_b = b_q + c_q;
    always_ff @(posedge clk) y <= (key_q == tag_q) ? sum_a : sum_b;
endmodule

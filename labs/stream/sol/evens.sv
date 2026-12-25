// 挑选器：只放偶数过去，奇数收下来就扔掉
module evens (
    input  logic       in_valid,
    output logic       in_ready,
    input  logic [7:0] in_data,
    output logic       out_valid,
    input  logic       out_ready,
    output logic [7:0] out_data
);
    logic keep;
    assign keep      = !in_data[0];
    assign out_valid = in_valid && keep;       // 奇数不往下送
    assign in_ready  = out_ready || !keep;     // 奇数不用等下游
    assign out_data  = in_data;
endmodule

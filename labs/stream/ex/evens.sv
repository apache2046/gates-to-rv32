// 练习：挑选器。只放偶数过去，奇数收下来就扔掉。
//   · 偶数：下游收走了，上游才算送出
//   · 奇数：马上收下，不用管下游收不收
//   · 不加寄存器，也不多花周期
// 现在它什么都放过去。
module evens (
    input  logic       in_valid,
    output logic       in_ready,
    input  logic [7:0] in_data,
    output logic       out_valid,
    input  logic       out_ready,
    output logic [7:0] out_data
);
    assign out_valid = in_valid;
    assign in_ready  = out_ready;
    assign out_data  = in_data;
endmodule

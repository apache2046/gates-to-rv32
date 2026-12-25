// 数前导零，对半分的写法：高一半全是 0 吗？是就跳过它，记下一位 1，只看低一半；五步看完
module clz32 (
    input  logic [31:0] a,
    output logic [5:0]  n
);
    logic [15:0] x16;
    logic [7:0]  x8;
    logic [3:0]  x4;
    logic [1:0]  x2;
    logic [4:0]  z;                             // z[k] = 1：这一步跳过了 2^k 个 0

    assign z[4] = (a[31:16]  == '0);  assign x16 = z[4] ? a[15:0]  : a[31:16];
    assign z[3] = (x16[15:8] == '0);  assign x8  = z[3] ? x16[7:0] : x16[15:8];
    assign z[2] = (x8[7:4]   == '0);  assign x4  = z[2] ? x8[3:0]  : x8[7:4];
    assign z[1] = (x4[3:2]   == '0);  assign x2  = z[1] ? x4[1:0]  : x4[3:2];
    assign z[0] = ~x2[1];

    assign n = (a == '0) ? 6'd32 : {1'b0, z};   // 全 0 时五步都“跳过”，得到 31，单独处理
endmodule

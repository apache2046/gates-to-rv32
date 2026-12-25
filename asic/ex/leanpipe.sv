// 练习 leanpipe：三级寄存器，数据陪着 valid 一起往前走，stall 为 1 时整条停住。
// 功能是对的，可是每一位数据都比需要的贵。让面积降到上限以下，看得见的行为不变：
//   out_valid 每个周期都要对；out_data 只在 out_valid 为 1 时有人看。
module leanpipe (
    input  logic        clk,
    input  logic        rst,            // 异步复位，高有效
    input  logic        stall,
    input  logic        in_valid,
    input  logic [31:0] in_data,
    output logic        out_valid,
    output logic [31:0] out_data
);
    logic [2:0]  valid;
    logic [31:0] d0, d1, d2;

    always_ff @(posedge clk or posedge rst)
        if (rst) begin
            valid <= 3'b000;
            d0    <= 32'd0;
            d1    <= 32'd0;
            d2    <= 32'd0;
        end else begin
            valid <= stall ? valid : {valid[1:0], in_valid};
            d0    <= stall ? d0 : in_data;
            d1    <= stall ? d1 : d0;
            d2    <= stall ? d2 : d1;
        end

    assign out_valid = valid[2];
    assign out_data  = d2;
endmodule

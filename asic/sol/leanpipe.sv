// 三级寄存器：只有 valid 复位。数据放在自己的 always_ff 里，不复位，共用一个使能
module leanpipe (
    input  logic        clk,
    input  logic        rst,
    input  logic        stall,
    input  logic        in_valid,
    input  logic [31:0] in_data,
    output logic        out_valid,
    output logic [31:0] out_data
);
    logic [2:0]  valid;
    logic [31:0] d0, d1, d2;

    // valid 决定数据算不算数，所以它必须从 0 开始
    always_ff @(posedge clk or posedge rst)
        if (rst)         valid <= 3'b000;
        else if (!stall) valid <= {valid[1:0], in_valid};

    // valid 为 0 的时候没有人看数据，它从什么值开始都行
    always_ff @(posedge clk)
        if (!stall) begin
            d0 <= in_data;
            d1 <= d0;
            d2 <= d1;
        end

    assign out_valid = valid[2];
    assign out_data  = d2;
endmodule

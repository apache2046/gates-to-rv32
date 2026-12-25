// 练习 delay 的参考答案：把推迟一个周期的那一级单独写成模块，用 generate 串起 N 个
module delay_stage #(
    parameter int W = 8
) (
    input  logic         clk,
    input  logic         rst,
    input  logic         in_valid,
    input  logic [W-1:0] in_data,
    output logic         out_valid,
    output logic [W-1:0] out_data
);
    always_ff @(posedge clk) begin
        if (rst) out_valid <= 1'b0;
        else     out_valid <= in_valid;
        out_data <= in_data;                    // 数据不用复位：valid 是 0 的时候没有人看它
    end
endmodule

module delay #(
    parameter int W = 8,
    parameter int N = 3
) (
    input  logic         clk,
    input  logic         rst,
    input  logic         in_valid,
    input  logic [W-1:0] in_data,
    output logic         out_valid,
    output logic [W-1:0] out_data
);
    if (N < 0) begin : g_check
        $error("delay: N must not be negative");
    end

    // 第 0 站是输入，第 N 站是输出，第 i 级把第 i 站搬到第 i + 1 站。N = 0 的时候一级也没有，两站是同一站
    logic [N:0]        valid;
    logic [N:0][W-1:0] data;

    assign valid[0]  = in_valid;
    assign data[0]   = in_data;
    assign out_valid = valid[N];
    assign out_data  = data[N];

    for (genvar i = 0; i < N; i++) begin : g_stage
        delay_stage #(.W(W)) u_stage (
            .clk, .rst,
            .in_valid(valid[i]),    .in_data(data[i]),
            .out_valid(valid[i+1]), .out_data(data[i+1])
        );
    end
endmodule

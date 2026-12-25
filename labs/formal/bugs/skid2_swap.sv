// 输出也打一拍的 skid buffer：两格，输出格和备用格。两个方向的长路径都切断了，代价是晚一个周期。
// 输出格堵住的那个周期，已经答应收下的一个数据先放进备用格；输出格一空，备用格里的先走。
module skid2 #(
    parameter int WIDTH = 8
) (
    input  logic             clk,
    input  logic             rst,
    input  logic             in_valid,
    output logic             in_ready,
    input  logic [WIDTH-1:0] in_data,
    output logic             out_valid,
    input  logic             out_ready,
    output logic [WIDTH-1:0] out_data
);
    logic             main_v, spare_v;          // 两格里有没有东西
    logic [WIDTH-1:0] main_d, spare_d;
    logic             move;                     // 输出格这个周期空着，或者正要被取走

    assign in_ready  = !spare_v;
    assign out_valid = main_v;
    assign out_data  = main_d;
    assign move      = out_ready || !main_v;

    always_ff @(posedge clk) begin
        if (rst) begin
            main_v  <= 1'b0;
            spare_v <= 1'b0;
        end else if (move) begin
            main_v  <= spare_v || in_valid;
            spare_v <= 1'b0;
        end else if (in_valid && in_ready) begin
            spare_v <= 1'b1;
        end
    end

    always_ff @(posedge clk) begin
        if (move)     main_d  <= in_valid ? in_data : spare_d;
        if (in_ready) spare_d <= in_data;
    end
endmodule

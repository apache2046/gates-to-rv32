// skid buffer：把 ready 这条往回走的长路径切断。
// 平时数据直接穿过去，不多花一个周期；下游突然不收的那个周期，把已经答应收下的一个数据先存起来。
module skid #(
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
    logic             full;             // 存着一个还没送出去的数据
    logic [WIDTH-1:0] kept;

    assign in_ready  = !full;           // 直接来自触发器：上游看不到 out_ready
    assign out_valid = full || in_valid;
    assign out_data  = in_valid ? in_data : kept;

    always_ff @(posedge clk) begin
        if (rst)            full <= 1'b0;
        else if (out_ready) full <= 1'b0;
        else if (in_valid)  full <= 1'b1;
    end

    always_ff @(posedge clk) begin
        if (!full) kept <= in_data;
    end
endmodule

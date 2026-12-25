// skid buffer：ready 也由触发器送出，两个方向的路径全部隔断。最多存 2 个数据，不停顿时每拍传一个
module skid #(
    parameter int W = 8
) (
    input  logic         clk,
    input  logic         rst,
    input  logic         in_valid,
    output logic         in_ready,
    input  logic [W-1:0] in_data,
    output logic         out_valid,
    input  logic         out_ready,
    output logic [W-1:0] out_data
);
    logic         full;                         // 备用格里有没有数据
    logic [W-1:0] spare;
    logic         go;                           // 输出格空着，或者本拍就要空出来

    assign in_ready = !full;
    assign go       = !out_valid || out_ready;

    always_ff @(posedge clk) begin
        if (rst) begin
            out_valid <= 1'b0;
            full      <= 1'b0;
        end else if (go) begin
            out_valid <= full || in_valid;      // 先送备用格里的，再送新来的
            full      <= 1'b0;
        end else if (in_valid) begin
            full      <= 1'b1;                  // 下游不收，而“收”已经答应出去了：放进备用格
        end
    end

    always_ff @(posedge clk) begin
        if (go)       out_data <= full ? spare : in_data;
        if (in_ready) spare    <= in_data;
    end
endmodule

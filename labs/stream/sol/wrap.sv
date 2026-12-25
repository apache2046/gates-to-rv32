// 给 start / done 接口的 slowsq 套上 valid / ready 的外壳
module wrap (
    input  logic        clk,
    input  logic        rst,
    input  logic        in_valid,
    output logic        in_ready,
    input  logic [7:0]  in_data,
    output logic        out_valid,
    input  logic        out_ready,
    output logic [15:0] out_data
);
    logic        start, busy, done;
    logic [15:0] y;

    slowsq u_sq (.clk(clk), .rst(rst), .start(start), .x(in_data), .busy(busy), .done(done), .y(y));

    // 没有在算、没有刚算完、上一个结果也有着落了，才开始新的一次
    assign in_ready = !busy && !done && (!out_valid || out_ready);
    assign start    = in_valid && in_ready;

    // done 只有一个周期，所以把结果存下来，一直举到下游收走
    always_ff @(posedge clk) begin
        if (rst)            out_valid <= 1'b0;
        else if (done)      out_valid <= 1'b1;
        else if (out_ready) out_valid <= 1'b0;
    end

    always_ff @(posedge clk) begin
        if (done) out_data <= y;
    end
endmodule

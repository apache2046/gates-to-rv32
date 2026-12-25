// 一份数据给两家。两家可以不同时收，都收到了才换下一份
module fork2 #(
    parameter int WIDTH = 8
) (
    input  logic             clk,
    input  logic             rst,
    input  logic             in_valid,
    output logic             in_ready,
    input  logic [WIDTH-1:0] in_data,
    output logic             a_valid,
    input  logic             a_ready,
    output logic [WIDTH-1:0] a_data,
    output logic             b_valid,
    input  logic             b_ready,
    output logic [WIDTH-1:0] b_data
);
    logic a_done, b_done;                      // 眼前这一份，它已经收过了

    assign a_valid  = in_valid && !a_done;     // 收过的不再给第二次
    assign b_valid  = in_valid && !b_done;
    assign a_data   = in_data;
    assign b_data   = in_data;
    assign in_ready = (a_done || a_ready) && (b_done || b_ready);

    always_ff @(posedge clk) begin
        if (rst || (in_valid && in_ready)) begin
            a_done <= 1'b0;                    // 两家都有了，换下一份，重新记
            b_done <= 1'b0;
        end else if (in_valid) begin
            a_done <= a_done || a_ready;
            b_done <= b_done || b_ready;
        end
    end
endmodule

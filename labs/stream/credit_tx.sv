// credit 流控的发送端。手里有几个名额，就能发几个；发一个用掉一个，对面还回来一个加一个。
// 往外的线只有 valid 和 data，没有 ready：发出去就一定收得下。
module credit_tx #(
    parameter int  WIDTH   = 8,
    parameter int  CREDITS = 8,
    localparam int CW      = $clog2(CREDITS + 1)
) (
    input  logic             clk,
    input  logic             rst,
    input  logic             in_valid,
    output logic             in_ready,
    input  logic [WIDTH-1:0] in_data,
    output logic             tx_valid,
    output logic [WIDTH-1:0] tx_data,
    input  logic             credit              // 为 1 的周期：对面腾出了一格
);
    logic [CW-1:0] left;                         // 还剩几个名额
    logic          send;

    assign in_ready = (left != '0);
    assign send     = in_valid && in_ready;

    always_ff @(posedge clk) begin
        if (rst) begin
            left     <= CW'(CREDITS);
            tx_valid <= 1'b0;
        end else begin
            tx_valid <= send;
            if (send && !credit) left <= left - 1'b1;
            if (credit && !send) left <= left + 1'b1;     // 同一个周期又发又还，正好抵消
        end
    end

    always_ff @(posedge clk) begin
        if (send) tx_data <= in_data;
    end
endmodule

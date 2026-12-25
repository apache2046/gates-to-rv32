// 发送端和接收端离得远：去的路上有 LAT 级寄存器，名额回来的路上也有 LAT 级
module credit_link #(
    parameter int WIDTH   = 8,
    parameter int CREDITS = 8,
    parameter int LAT     = 2                     // 不小于 1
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
    logic             tx_valid, credit;
    logic [WIDTH-1:0] tx_data;
    logic             go   [LAT];                 // 路上的寄存器：不用握手，只管往前挪
    logic             back [LAT];
    logic [WIDTH-1:0] d    [LAT];

    credit_tx #(.WIDTH(WIDTH), .CREDITS(CREDITS)) u_tx (
        .clk(clk), .rst(rst), .in_valid(in_valid), .in_ready(in_ready), .in_data(in_data),
        .tx_valid(tx_valid), .tx_data(tx_data), .credit(back[LAT-1])
    );
    credit_rx #(.WIDTH(WIDTH), .CREDITS(CREDITS)) u_rx (
        .clk(clk), .rst(rst), .rx_valid(go[LAT-1]), .rx_data(d[LAT-1]), .credit(credit),
        .out_valid(out_valid), .out_ready(out_ready), .out_data(out_data)
    );

    always_ff @(posedge clk) begin
        for (int i = 0; i < LAT; i++) begin
            go[i]   <= !rst && ((i == 0) ? tx_valid : go[i-1]);
            back[i] <= !rst && ((i == 0) ? credit   : back[i-1]);
            d[i]    <= (i == 0) ? tx_data : d[i-1];
        end
    end
endmodule

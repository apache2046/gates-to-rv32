// 省掉了确认线：发送端送出一个字之后数 8 个周期，就认为对面一定收到了
module cdc_hs #(
    parameter int W = 8
) (
    input  logic         clk_a,
    input  logic         rst_a,
    input  logic         a_valid,
    output logic         a_ready,
    input  logic [W-1:0] a_data,

    input  logic         clk_b,
    input  logic         rst_b,
    output logic         b_valid,
    input  logic         b_ready,
    output logic [W-1:0] b_data
);
    logic [W-1:0] hold;
    logic         req_a, req_b, req_q;
    logic [3:0]   wait_a;

    assign a_ready = (wait_a == 4'd0);

    always_ff @(posedge clk_a) begin
        if (rst_a) begin
            req_a  <= 1'b0;
            wait_a <= 4'd0;
        end else if (a_valid && a_ready) begin
            hold   <= a_data;
            req_a  <= ~req_a;
            wait_a <= 4'd8;
        end else if (wait_a != 4'd0) begin
            wait_a <= wait_a - 4'd1;
        end
    end

    sync2 u_req (.clk(clk_b), .d(req_a), .q(req_b));

    always_ff @(posedge clk_b) begin
        if (rst_b) begin
            req_q   <= 1'b0;
            b_valid <= 1'b0;
        end else begin
            req_q <= req_b;
            if (req_b != req_q) begin
                b_data  <= hold;
                b_valid <= 1'b1;
            end else if (b_ready) begin
                b_valid <= 1'b0;
            end
        end
    end
endmodule

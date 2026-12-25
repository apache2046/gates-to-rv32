// 串口发送器，8N1 格式：1 个起始位（0）、8 个数据位（低位先发）、1 个停止位（1）。
// 错误版本。和 uart_tx.sv 只差一行。
module uart_tx #(
    parameter int CLKS_PER_BIT = 16
) (
    input  logic       clk,
    input  logic       rst,
    input  logic       valid,
    input  logic [7:0] data,
    output logic       ready,
    output logic       tx
);
    localparam int CW = $clog2(CLKS_PER_BIT);

    typedef enum logic [1:0] {IDLE, START, DATA, STOP} state_t;

    state_t        state;
    logic [CW-1:0] clk_cnt;
    logic [2:0]    bit_idx;
    logic [7:0]    shreg;
    logic          bit_done;

    assign bit_done = (clk_cnt == CW'(CLKS_PER_BIT - 1));
    assign ready    = (state == IDLE) || (state == STOP && bit_done);

    always_ff @(posedge clk) begin
        if (rst) begin
            state   <= IDLE;
            tx      <= 1'b1;
            clk_cnt <= '0;
            bit_idx <= 3'd0;
            shreg   <= 8'd0;
        end else begin
            clk_cnt <= (state == IDLE || bit_done) ? '0 : clk_cnt + 1'b1;

            if (bit_done) begin
                case (state)
                    START: begin
                        tx      <= shreg[0];
                        bit_idx <= 3'd0;
                        state   <= DATA;
                    end
                    DATA: begin
                        bit_idx <= bit_idx + 3'd1;
                        if (bit_idx == 3'd7) begin
                            tx    <= 1'b1;
                            state <= STOP;
                        end else begin
                            tx    <= shreg[1];
                        end
                    end
                    STOP:    state <= IDLE;
                    default: state <= IDLE;
                endcase
            end

            if (valid && ready) begin
                shreg <= data;
                tx    <= 1'b0;
                state <= START;
            end
        end
    end
endmodule

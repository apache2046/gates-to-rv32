// 案子二：另一个人写的串口发送器，端口和上一章的 uart_tx.sv 一样，只是时钟倒着数。有一处毛病，正文“三个案子”里追。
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
    localparam int CW = $clog2(CLKS_PER_BIT + 1);

    typedef enum logic [1:0] {IDLE, START, DATA, STOP} state_t;

    state_t        state;
    logic [CW-1:0] left;                    // 这一位还剩几个周期
    logic [2:0]    bit_idx;
    logic [7:0]    shreg;

    assign ready = (state == IDLE);

    always_ff @(posedge clk) begin
        if (rst) begin
            state   <= IDLE;
            tx      <= 1'b1;
            left    <= '0;
            bit_idx <= 3'd0;
            shreg   <= 8'd0;
        end else if (state == IDLE) begin
            if (valid) begin
                shreg   <= data;
                tx      <= 1'b0;            // 起始位
                left    <= CW'(CLKS_PER_BIT);
                bit_idx <= 3'd0;
                state   <= START;
            end
        end else if (left != '0) begin
            left <= left - 1'b1;
        end else begin                      // 这一位发完了，换下一位
            left <= CW'(CLKS_PER_BIT);
            case (state)
                START: begin
                    tx    <= shreg[0];
                    state <= DATA;
                end
                DATA: begin
                    shreg   <= {1'b0, shreg[7:1]};
                    bit_idx <= bit_idx + 3'd1;
                    if (bit_idx == 3'd7) begin
                        tx    <= 1'b1;      // 停止位
                        state <= STOP;
                    end else begin
                        tx <= shreg[1];
                    end
                end
                default: state <= IDLE;
            endcase
        end
    end
endmodule

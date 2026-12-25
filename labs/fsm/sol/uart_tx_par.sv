// 参考答案：带奇偶校验的串口发送器。比 uart_tx.sv 多一个状态 PAR 和一只触发器 par_bit
module uart_tx_par #(
    parameter int CLKS_PER_BIT = 16,
    parameter int PARITY       = 0          // 0 没有，1 奇校验，2 偶校验
) (
    input  logic       clk,
    input  logic       rst,
    input  logic       valid,
    input  logic [7:0] data,
    output logic       ready,
    output logic       tx
);
    localparam int CW = $clog2(CLKS_PER_BIT);

    typedef enum logic [2:0] {IDLE, START, DATA, PAR, STOP} state_t;

    state_t        state;
    logic [CW-1:0] clk_cnt;
    logic [2:0]    bit_idx;
    logic [7:0]    shreg;
    logic          par_bit;                 // 收下字节的时候就算好，免得等 shreg 移空了才想起来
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
            par_bit <= 1'b0;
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
                        shreg   <= {1'b0, shreg[7:1]};
                        bit_idx <= bit_idx + 3'd1;
                        if (bit_idx != 3'd7) begin
                            tx    <= shreg[1];
                        end else if (PARITY != 0) begin
                            tx    <= par_bit;
                            state <= PAR;
                        end else begin
                            tx    <= 1'b1;
                            state <= STOP;
                        end
                    end
                    PAR: begin
                        tx    <= 1'b1;
                        state <= STOP;
                    end
                    STOP:    state <= IDLE;
                    default: state <= IDLE;
                endcase
            end
            if (valid && ready) begin
                shreg   <= data;
                par_bit <= (PARITY == 1) ? ~^data : ^data;      // ^data：1 的个数是奇数时为 1
                tx      <= 1'b0;
                state   <= START;
            end
        end
    end
endmodule

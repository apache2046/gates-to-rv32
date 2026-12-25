// 练习 uart_chk 用的串口发送器。V = 0 是[状态机]那一章的正确版本；V = 1 – 5 各藏了一个错。
// 先做练习，再往下看。
module uart_dut #(
    parameter int V            = 0,
    parameter int CLKS_PER_BIT = 4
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
    assign ready    = (state == IDLE) || (state == STOP && bit_done && V != 2);         // V = 2：停止位发完了还不肯收，多拖一个周期

    always_ff @(posedge clk) begin
        if (rst) begin
            state   <= IDLE;
            tx      <= (V != 3);                                                        // V = 3：复位值错了，线一上来是低的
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
                        shreg   <= {1'b0, shreg[7:1]};
                        bit_idx <= bit_idx + 3'd1;
                        if (bit_idx == 3'd7) begin
                            tx    <= (V != 5);                                                  // V = 5：停止位的第一个周期是低的
                            state <= STOP;
                        end else begin
                            tx    <= shreg[1];
                        end
                    end
                    default: state <= IDLE;
                endcase
            end
            if (V == 1 && state == START && clk_cnt == CW'(CLKS_PER_BIT - 2)) tx <= shreg[0];      // V = 1：起始位早收了一个周期，第 0 位提前出场
            if (V == 5 && state == STOP && clk_cnt == '0) tx <= 1'b1;
            if (valid && ready) begin
                shreg   <= (V == 4) ? {data[7], data[5], data[6], data[4:0]} : data;    // V = 4：第 5、6 位调了个
                tx      <= 1'b0;
                state   <= START;
                clk_cnt <= '0;
            end
        end
    end
endmodule

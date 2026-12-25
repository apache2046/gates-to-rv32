// 串口发送器的另一种写法：发第几位也画成状态，8 个数据位就是 8 个状态，一共 11 个。
// 端口和行为与 uart_tx.sv 完全一样，能通过同一套测试。留着它，是为了比较。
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

    typedef enum logic [3:0] {IDLE, START, B0, B1, B2, B3, B4, B5, B6, B7, STOP} state_t;

    state_t        state, next;
    logic [CW-1:0] clk_cnt;
    logic [7:0]    hold;                   // 不移位，原样存着，用状态去挑
    logic          bit_done, next_tx;

    assign bit_done = (clk_cnt == CW'(CLKS_PER_BIT - 1));
    assign ready    = (state == IDLE) || (state == STOP && bit_done);

    always_comb begin
        next = state;
        if (bit_done) begin
            case (state)
                START:   next = B0;
                B0:      next = B1;
                B1:      next = B2;
                B2:      next = B3;
                B3:      next = B4;
                B4:      next = B5;
                B5:      next = B6;
                B6:      next = B7;
                B7:      next = STOP;
                default: next = IDLE;
            endcase
        end
        if (valid && ready) next = START;
    end

    always_comb begin
        case (next)
            START:   next_tx = 1'b0;
            B0:      next_tx = hold[0];
            B1:      next_tx = hold[1];
            B2:      next_tx = hold[2];
            B3:      next_tx = hold[3];
            B4:      next_tx = hold[4];
            B5:      next_tx = hold[5];
            B6:      next_tx = hold[6];
            B7:      next_tx = hold[7];
            default: next_tx = 1'b1;
        endcase
    end

    always_ff @(posedge clk) begin
        if (rst) begin
            state   <= IDLE;
            tx      <= 1'b1;
            clk_cnt <= '0;
            hold    <= 8'd0;
        end else begin
            state   <= next;
            tx      <= next_tx;
            clk_cnt <= (state == IDLE || bit_done) ? '0 : clk_cnt + 1'b1;
            if (valid && ready) hold <= data;
        end
    end
endmodule

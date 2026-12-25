// 接收器的另一种常见写法：先把时钟分频成“每位 16 个”的节拍，状态机只在节拍上走，在第 7、8、9 个节拍采样。
// 分频只能取整数：DIV = CLKS_PER_BIT ÷ 16，四舍五入。舍掉的零头，每过一位就要付一次。端口和 ../uart_rx.sv 一样。
module uart_rx #(
    parameter int CLKS_PER_BIT = 16
) (
    input  logic       clk,
    input  logic       rst,
    input  logic       rx,
    output logic       valid,
    output logic [7:0] data,
    input  logic       ready,
    output logic       frame_err,
    output logic       overrun
);
    localparam int DIV = (CLKS_PER_BIT + 8) / 16;
    localparam int DW  = $clog2(DIV + 1);

    typedef enum logic [2:0] {QUIET, IDLE, START, DATA, STOP} state_t;

    state_t        state;
    logic          rx_meta, rx_s;
    logic [DW-1:0] div;
    logic          tick;                    // 每 DIV 个周期高一次
    logic [3:0]    cnt;                     // 这一位里的第几个节拍
    logic [2:0]    bit_idx;
    logic [7:0]    shreg;
    logic [1:0]    smp;
    logic          vote;

    always_ff @(posedge clk) begin
        if (rst) {rx_s, rx_meta} <= 2'b00;
        else     {rx_s, rx_meta} <= {rx_meta, rx};
    end

    assign tick = (div == DW'(DIV - 1));
    assign vote = (smp[1] && smp[0]) || (smp[1] && rx_s) || (smp[0] && rx_s);

    always_ff @(posedge clk) begin
        if (rst) begin
            state     <= QUIET;
            div       <= '0;
            cnt       <= 4'd0;
            bit_idx   <= 3'd0;
            shreg     <= 8'd0;
            smp       <= 2'b11;
            valid     <= 1'b0;
            data      <= 8'd0;
            frame_err <= 1'b0;
            overrun   <= 1'b0;
        end else begin
            frame_err <= 1'b0;
            overrun   <= 1'b0;
            if (valid && ready) valid <= 1'b0;
            div <= tick ? '0 : div + 1'b1;

            if (tick) begin
                cnt <= cnt + 4'd1;
                if (cnt == 4'd7 || cnt == 4'd8) smp <= {smp[0], rx_s};
                case (state)
                    QUIET: if (rx_s) state <= IDLE;
                    IDLE: begin
                        cnt <= 4'd0;
                        if (!rx_s) begin
                            cnt   <= 4'd1;
                            state <= START;
                        end
                    end
                    START: begin
                        if (cnt == 4'd9 && vote) state <= IDLE;
                        else if (cnt == 4'd15)   state <= DATA;
                    end
                    DATA: begin
                        if (cnt == 4'd9) shreg <= {vote, shreg[7:1]};
                        if (cnt == 4'd15) begin
                            bit_idx <= bit_idx + 3'd1;
                            if (bit_idx == 3'd7) state <= STOP;
                        end
                    end
                    STOP: if (cnt == 4'd9) begin
                        if (!vote) begin
                            frame_err <= 1'b1;
                            state     <= QUIET;
                        end else begin
                            state <= IDLE;
                            if (valid && !ready) begin
                                overrun <= 1'b1;
                            end else begin
                                data  <= shreg;
                                valid <= 1'b1;
                            end
                        end
                    end
                    default: state <= QUIET;
                endcase
            end
        end
    end
endmodule

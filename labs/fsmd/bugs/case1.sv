// 案子一：串口乘法器的顶层。有一处毛病，正文“三个案子”里追。
module mulsys #(
    parameter int CLKS_PER_BIT = 16
) (
    input  logic clk,
    input  logic rst,
    input  logic rx,
    output logic tx,
    output logic err                        // 收字节的时候出过错（帧错误，或者来不及取）
);
    logic        rx_valid, rx_ready, frame_err, overrun;
    logic [7:0]  rx_data, a;
    logic        start, busy, done;
    logic [15:0] p;
    logic        tx_valid, tx_ready;
    logic [7:0]  tx_data;

    uart_rx #(.CLKS_PER_BIT(CLKS_PER_BIT)) u_rx (
        .clk, .rst, .rx, .valid(rx_valid), .data(rx_data), .ready(rx_ready), .frame_err, .overrun);

    mulseq #(.N(8)) u_mul (
        .clk, .rst, .start, .a, .b(rx_data), .busy, .done, .p);

    uart_tx #(.CLKS_PER_BIT(CLKS_PER_BIT)) u_tx (
        .clk, .rst, .valid(tx_valid), .data(tx_data), .ready(tx_ready), .tx);

    typedef enum logic [2:0] {GET_A, GET_B, MUL, PUT_HI, PUT_LO} state_t;
    state_t state;

    assign rx_ready = (state == GET_A) || (state == GET_B);
    assign start    = (state == GET_B) && rx_valid;             // 第二个字节一到就开始算
    assign tx_valid = (state == PUT_HI) || (state == PUT_LO);
    assign tx_data  = (state == PUT_HI) ? p[15:8] : p[7:0];

    always_ff @(posedge clk) begin
        if (rst) begin
            state <= GET_A;
            a     <= 8'd0;
        end else begin
            case (state)
                GET_A: if (rx_valid) begin
                    a     <= rx_data;
                    state <= state_t'(state + 3'd1);
                end
                GET_B:   if (rx_valid) state <= state_t'(state + 3'd1);
                MUL:     if (done)     state <= state_t'(state + 3'd1);
                PUT_HI:  if (tx_ready) state <= state_t'(state + 3'd1);
                PUT_LO:  if (tx_ready) state <= state_t'(state + 3'd1);
                default: ;
            endcase
        end
    end

    always_ff @(posedge clk) begin
        if (rst)                       err <= 1'b0;
        else if (frame_err || overrun) err <= 1'b1;             // 出过一次就一直亮着
    end

    logic unused;
    assign unused = &{1'b0, busy};
endmodule

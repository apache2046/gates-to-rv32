// 两格的 skid buffer：valid、data、ready 三样都被寄存器切断，每个周期仍然能过一个数
module regslice #(
    parameter int WIDTH = 8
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
    typedef enum logic [1:0] {EMPTY, BUSY, FULL} state_t;    // 里面有 0、1、2 个数
    state_t           state;
    logic [WIDTH-1:0] spare;                                 // 第二格：out_data 被占着时，新来的放这里
    logic             push, pop;

    assign in_ready  = (state != FULL);
    assign out_valid = (state != EMPTY);
    assign push      = in_valid  && in_ready;
    assign pop       = out_valid && out_ready;

    always_ff @(posedge clk) begin
        if (rst) state <= EMPTY;
        else begin
            case (state)
                EMPTY:   if (push)         state <= BUSY;
                BUSY:    if (push && !pop) state <= FULL;
                    else if (!push && pop) state <= EMPTY;
                default: if (pop)          state <= BUSY;
            endcase
        end
    end

    always_ff @(posedge clk) begin
        if (state == FULL) begin
            if (pop) out_data <= spare;                      // 第二格挪到第一格
        end else if (state == EMPTY || pop) begin
            out_data <= in_data;                             // 第一格空着，或者正好腾出来
        end
        if (push) spare <= in_data;                          // 每次都抄一份；只有进了 FULL 才用得上
    end
endmodule

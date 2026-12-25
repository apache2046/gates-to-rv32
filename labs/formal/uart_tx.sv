// 串口发送器：起始位 0、八个数据位（低位在前）、停止位 1，每一位占 CPB 个周期。
// 真实的 CPB 有几百（100 MHz、115200 波特时是 868），形式验证时缩成个位数。
module uart_tx #(
    parameter int CPB = 868
) (
    input  logic       clk,
    input  logic       rst,
    input  logic       valid,
    output logic       ready,
    input  logic [7:0] data,
    output logic       tx
);
    localparam int CW = $clog2(CPB);
    logic          busy;
    logic [CW-1:0] tick;                    // 这一位已经过了几个周期
    logic [3:0]    nth;                     // 正在发第几位：0 起始位，1 – 8 数据位，9 停止位
    logic [8:0]    shift;                   // 还没发完的位，最低位就是线上的那一位

    assign ready = !busy;
    assign tx    = busy ? shift[0] : 1'b1;

    always_ff @(posedge clk) begin
        if (rst) begin
            busy <= 1'b0;
        end else if (!busy) begin
            busy  <= valid;
            tick  <= '0;
            nth   <= 4'd0;
            shift <= {data, 1'b0};
        end else if (tick != CW'(CPB - 1)) begin
            tick <= tick + 1'b1;
        end else begin
            tick  <= '0;
            nth   <= nth + 4'd1;
            shift <= {1'b1, shift[8:1]};
            if (nth == 4'd9) busy <= 1'b0;
        end
    end

`ifdef FORMAL
    logic first;
    initial first = 1'b1;
    always @(posedge clk) begin
        first <= 1'b0;
        if (first) assume (rst);
    end

    // 参考模型：收下一个字节之后第 age 个周期，线上应当是 frame 的第 age / CPB 位
    localparam int LEN = 10 * CPB;
    localparam int AW  = $clog2(LEN + 1);
    logic          going;
    logic [AW-1:0] age;
    logic [9:0]    frame;
    initial going = 1'b0;
    always @(posedge clk) begin
        if (rst) going <= 1'b0;
        else if (valid && ready) begin
            going <= 1'b1;
            age   <= '0;
            frame <= {1'b1, data, 1'b0};
        end else begin
            age <= age + 1'b1;
            if (age == AW'(LEN - 1)) going <= 1'b0;
        end
    end
    always @(posedge clk) begin
        if (!first && !rst) begin
            a_bit:   assert (!going || tx == frame[4'(age / AW'(CPB))]);
            a_ready: assert (ready == !going);
            c_done:  cover (going && age == AW'(LEN - 1) && frame[8:1] == 8'h5A);
        end
    end
`endif
endmodule

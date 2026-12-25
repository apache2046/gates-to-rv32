// SPI 的移位器：和对方交换一个字节。模式 0：SCK 平时是 0，上升沿采样，下降沿换下一位；高位先走。
//   valid 和 ready 都是 1 的沿，收下要送出去的字节 tx；8 位换完的那个周期 done = 1，rx 是对方送来的字节。
//   done 的那个周期 ready 已经是 1：下一个字节接得上，SCK 中间不停。
module spi_shift (
    input  logic       clk,
    input  logic       rst,
    input  logic [7:0] div,              // SCK 的半个周期 = div + 1 个时钟周期
    input  logic       valid,
    input  logic [7:0] tx,
    output logic       ready,
    output logic       busy,
    output logic       done,
    output logic [7:0] rx,
    output logic       sck,
    output logic       mosi,
    input  logic       miso
);
    logic [7:0] shreg, cnt;
    logic [2:0] left;                    // 这一位之后还有几位
    logic       bit_in;                  // 上升沿采到的那一位，下降沿才移进 shreg
    logic       half;

    assign half  = (cnt == 8'd0);                           // 半个 SCK 周期走完了
    assign done  = busy && half && sck && (left == 3'd0);
    assign ready = !busy || done;
    assign rx    = {shreg[6:0], bit_in};
    assign mosi  = shreg[7];

    always_ff @(posedge clk) begin
        if (rst) begin
            busy   <= 1'b0;
            sck    <= 1'b0;
            shreg  <= 8'd0;
            cnt    <= 8'd0;
            left   <= 3'd0;
            bit_in <= 1'b0;
        end else if (valid && ready) begin                  // 装入：最高位立刻出现在 mosi 上，SCK 先低半个周期
            busy  <= 1'b1;
            sck   <= 1'b0;
            shreg <= tx;
            cnt   <= div;
            left  <= 3'd7;
        end else if (busy) begin
            cnt <= half ? div : cnt - 8'd1;
            if (half) begin
                sck <= !sck;
                if (!sck) begin                             // 上升沿：看对方送来的这一位
                    bit_in <= miso;
                end else begin                              // 下降沿：两边一起换下一位
                    shreg <= rx;
                    left  <= left - 3'd1;
                    if (left == 3'd0) busy <= 1'b0;
                end
            end
        end
    end
endmodule

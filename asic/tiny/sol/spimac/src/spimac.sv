// SPI 从机（模式 0）加一个乘加器。SCK 只当普通的输入来采样，整个设计只有 clk 一个时钟。
//   80            清零
//   01 a b a b …  每两个有符号字节是一对，乘起来加进累加器
//   02 …          读累加器，24 位，高位先出
module spimac (
    input  logic               clk,
    input  logic               rst,
    input  logic               cs_n,
    input  logic               mosi,
    input  logic               sck,
    output logic               miso,
    output logic               miso_oe,
    output logic signed [23:0] acc
);
    // 三个输入都和 clk 没有关系，先过两级触发器；SCK 多存一级，用来认沿
    logic [2:0] sck_q;
    logic [1:0] cs_q, mosi_q;
    always_ff @(posedge clk) begin
        sck_q  <= {sck_q[1:0], sck};
        cs_q   <= {cs_q[0], cs_n};
        mosi_q <= {mosi_q[0], mosi};
    end
    wire rise = sck_q[2:1] == 2'b01;
    wire fall = sck_q[2:1] == 2'b10;
    wire on   = !cs_q[1];

    logic        [2:0]  bits;               // 这个字节收了几位
    logic        [6:0]  sh;                 // 已经收到的位
    logic               first, have_a;      // 还在收命令；一对里的第一个数已经到了
    logic        [7:0]  cmd;
    logic signed [7:0]  a;
    logic        [23:0] out;
    wire         [7:0]  now = {sh, mosi_q[1]};      // 收满 8 位的那一下，完整的字节
    wire  signed [15:0] prod = a * $signed(now);

    assign miso_oe = on;

    always_ff @(posedge clk) begin
        if (rst) begin
            bits <= 3'd0;
            first <= 1'b1;
            have_a <= 1'b0;
            cmd <= 8'd0;
            acc <= 24'sd0;
            out <= 24'd0;
            miso <= 1'b0;
        end else if (!on) begin                     // 片选拉高：命令结束，没送完的都不算
            bits <= 3'd0;
            first <= 1'b1;
            have_a <= 1'b0;
            miso <= 1'b0;
        end else begin
            if (rise) begin
                sh <= now[6:0];
                bits <= bits + 3'd1;
                if (bits == 3'd7) begin
                    first <= 1'b0;
                    if (first) begin
                        cmd <= now;
                        if (now == 8'h80) acc <= 24'sd0;
                        out <= now == 8'h02 ? acc : 24'd0;
                    end else if (cmd == 8'h01) begin
                        have_a <= !have_a;
                        if (have_a) acc <= acc + 24'(prod);
                        else        a <= now;
                    end
                end
            end
            if (fall) begin             // 下降沿之后换下一位，主机在上升沿来取
                miso <= out[23];
                out <= {out[22:0], 1'b0};
            end
        end
    end
endmodule

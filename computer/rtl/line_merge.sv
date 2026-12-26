// 两个人说话，一只耳朵听：把外面来的串口线和键盘打出来的字节，合成一根线送给处理器的串口。
// 对处理器来说，键盘上按一个键，和电脑那头敲一个键，没有任何区别。
//
// 不能把两根线简单地“与”在一起：正在从电脑往这边传程序的时候碰一下键盘，两边的字节就叠坏了。
// 所以外面来的字节也先收完整，再重新发一遍；键盘的字节插在它们的空当里。
//   会不会越积越多？这里发得比外面快 1.7%（39 062 对 38 400），所以插进去一个字节以后，每转发一个就追回一点。
//   追上之前 tx 一直不空，键盘的下一个字节插不进来。因此最多欠一个字节，uart16_rx 的 data 正好替我们存着它。
module line_merge (
    input  logic       clk,
    input  logic       rst,
    input  logic       tick,                 // 每 1/16 位一次
    input  logic       line_in,              // 外面的串口线，直接接引脚
    output logic       line_out,             // 去处理器的 rx
    input  logic       valid,                // 键盘的字节
    input  logic [7:0] data,
    output logic       ready
);
    logic       got, frame_err, brk, have, tx_ready, busy;
    logic [7:0] ch;
    uart16_rx u_rx (.clk, .rst, .tick, .rx(line_in), .got, .data(ch), .frame_err, .brk);
    uart16_tx u_tx (.clk, .rst, .tick, .valid(have || valid), .data(have ? ch : data), .ready(tx_ready), .busy, .tx(line_out));

    assign ready = tx_ready && !have;        // 外面的先走
    always_ff @(posedge clk) begin
        if (tx_ready)          have <= 1'b0;
        if (got && !frame_err) have <= 1'b1;
        if (rst)               have <= 1'b0;
    end

    logic unused;
    assign unused = &{1'b0, brk, busy};
endmodule

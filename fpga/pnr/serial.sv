// 串口的一收一发，首尾相接。一百来个单元，正好拿来看布局：不大，连线又够乱。
module serial (
    input  logic       clk,
    input  logic       rst,
    input  logic       tick,
    input  logic       rx,
    output logic       tx,
    output logic [7:0] data,
    output logic       valid,
    output logic       bad
);
    logic ready, busy, brk;
    uart16_rx u_rx (.clk, .rst, .tick, .rx, .got(valid), .data, .frame_err(bad), .brk(brk));
    uart16_tx u_tx (.clk, .rst, .tick, .valid(valid && ready), .data, .ready, .busy, .tx);

    logic unused;
    assign unused = &{1'b0, busy, brk};
endmodule

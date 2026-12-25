// @title interface 与 modport：一束信号当一个端口
// @kind  design
`ifndef ONLY_TB
interface stream_if;
    logic       valid, ready;
    logic [7:0] data;
    modport src (output valid, data, input  ready);
    modport dst (input  valid, data, output ready);
endinterface

module maker (stream_if.src s, input logic go, input logic [7:0] d);
    assign s.valid = go;
    assign s.data  = d;
endmodule

module taker (stream_if.dst s, input logic clk, rst, room, output logic [7:0] total);
    assign s.ready = room;
    always_ff @(posedge clk)
        if (rst)                     total <= '0;
        else if (s.valid && s.ready) total <= total + s.data;
endmodule

module dut (input logic clk, rst, go, room, input logic [7:0] d, output logic [7:0] total);
    stream_if bus ();
    maker m (.s(bus), .go(go), .d(d));
    taker t (.s(bus), .clk(clk), .rst(rst), .room(room), .total(total));
endmodule
`endif

`ifndef ONLY_DUT
module tb;
    `include "check.svh"
    logic clk = 0, rst = 1, go = 0, room = 0;
    logic [7:0] d = 8'd5, total;
    dut u (.clk(clk), .rst(rst), .go(go), .room(room), .d(d), .total(total));
    always #5 clk = ~clk;
    initial begin
        @(negedge clk) rst = 0; go = 1;              // 只有 valid：不动
        @(negedge clk) `CHECK(total, 8'd0)
        room = 1;                                    // 两边都好：收一个
        @(negedge clk) `CHECK(total, 8'd5)
        d = 8'd7;
        @(negedge clk) `CHECK(total, 8'd12)
        go = 0;
        @(negedge clk) `CHECK(total, 8'd12)
        `DONE
    end
endmodule
`endif

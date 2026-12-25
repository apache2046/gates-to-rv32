// 收数的一方想把 valid 清掉。它只该看，不该写
module greedy (
    input  logic  clk,
    stream_if.dst in,
    output logic  got
);
    assign in.ready = 1'b1;
    assign in.valid = 1'b0;

    always_ff @(posedge clk) got <= in.valid && in.data[0];
endmodule

module iface_dir (
    input  logic       clk,
    input  logic       valid,
    input  logic [7:0] data,
    output logic       ready,
    output logic       got
);
    stream_if #(.W(8)) s ();

    assign s.valid = valid;
    assign s.data  = data;
    assign ready   = s.ready;

    greedy u_greedy (.clk, .in(s), .got);
endmodule

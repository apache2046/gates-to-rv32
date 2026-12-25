// 和 panel/rtl/cmd_rx.sv 做同一件事，两头的握手线各换成一个 interface 端口
module cmd_rx (
    input  logic  clk,
    input  logic  rst,
    stream_if.dst bytes,
    input  logic  byte_bad,                     // 高一个周期：刚才有一个字节传坏了，或者来不及取
    stream_if.src cmds
);
    logic       have_first;                     // 前一半已经到了
    logic [7:0] first;

    assign bytes.ready = !have_first || cmds.ready;
    assign cmds.valid  = have_first && bytes.valid;
    assign cmds.data   = {first, bytes.data};

    always_ff @(posedge clk) begin
        if (rst || byte_bad)                 have_first <= 1'b0;
        else if (bytes.valid && bytes.ready) have_first <= !have_first;
    end

    always_ff @(posedge clk) begin
        if (bytes.valid && !have_first) first <= bytes.data;
    end
endmodule

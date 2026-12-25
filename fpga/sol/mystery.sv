// 四位格雷码计数器：先换成二进制，加一，再换回来。每一步只有一位变化。
module mystery (
    input  logic       clk,
    input  logic       rst,
    output logic [3:0] q
);
    logic [3:0] bin, next;
    assign bin  = {q[3], q[3] ^ q[2], q[3] ^ q[2] ^ q[1], ^q};
    assign next = bin + 4'd1;
    always_ff @(posedge clk)
        if (rst) q <= 4'd0;
        else     q <= next ^ (next >> 1);
endmodule

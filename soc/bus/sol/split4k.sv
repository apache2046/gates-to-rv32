// 三个上限取最小
module split4k (
    input  logic [31:0] addr,
    input  logic [15:0] left,
    output logic [7:0]  len
);
    logic [15:0] room, n;
    assign room = 16'd512 - {7'd0, addr[11:3]};       // 到下一个 4 KB 边界还有几拍
    always_comb begin
        n = left;
        if (n > 16'd256) n = 16'd256;                 // INCR 最多 256 拍
        if (n > room)    n = room;
    end
    assign len = 8'(n - 16'd1);

    logic unused;
    assign unused = &{1'b0, addr[31:12], addr[2:0]};
endmodule

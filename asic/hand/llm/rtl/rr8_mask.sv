// 两个固定优先级：先看 ptr 以上的请求，那里没有再看全部。
module rr8 (
    input  logic [7:0] req,
    input  logic [2:0] ptr,
    output logic [7:0] gnt
);
    logic [7:0] up, lo_hot, hi_hot;
    assign up     = req & (8'hff << ptr);
    assign hi_hot = up & (~up + 8'd1);
    assign lo_hot = req & (~req + 8'd1);
    assign gnt    = |up ? hi_hot : lo_hot;
endmodule

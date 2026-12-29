// 转过去，用固定优先级挑，再转回来。
module rr8 (
    input  logic [7:0] req,
    input  logic [2:0] ptr,
    output logic [7:0] gnt
);
    logic [7:0] r, g;
    assign r   = 8'({req, req} >> ptr);
    assign g   = r & (~r + 8'd1);
    assign gnt = 8'({g, g} << ptr >> 8);
endmodule

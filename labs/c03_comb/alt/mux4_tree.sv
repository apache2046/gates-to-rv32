// 四选一，写法三：用 sel 的两位分两层选，每层都是二选一
module mux4 (
    input  logic [7:0] d0, d1, d2, d3,
    input  logic [1:0] sel,
    output logic [7:0] y
);
    logic [7:0] lo, hi;
    assign lo = sel[0] ? d1 : d0;
    assign hi = sel[0] ? d3 : d2;
    assign y  = sel[1] ? hi : lo;
endmodule

// 四选一，写法一：case。四路平等，没有先后
module mux4 (
    input  logic [7:0] d0, d1, d2, d3,
    input  logic [1:0] sel,
    output logic [7:0] y
);
    always_comb begin
        case (sel)
            2'd0:    y = d0;
            2'd1:    y = d1;
            2'd2:    y = d2;
            default: y = d3;
        endcase
    end
endmodule

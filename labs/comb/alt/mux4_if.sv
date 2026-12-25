// 四选一，写法二：if / else if。条件从上到下排队，前面的先说了算
module mux4 (
    input  logic [7:0] d0, d1, d2, d3,
    input  logic [1:0] sel,
    output logic [7:0] y
);
    always_comb begin
        if (sel == 2'd0)      y = d0;
        else if (sel == 2'd1) y = d1;
        else if (sel == 2'd2) y = d2;
        else                  y = d3;
    end
endmodule

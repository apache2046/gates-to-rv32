module t (input logic [3:0][7:0] a, input logic [1:0] i, output logic [7:0] y);
    assign y = a[i];
endmodule

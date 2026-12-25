module t #(parameter int N = 2) (input logic [7:0] a, output logic [7:0] y);
    logic [1:0][3:0] p;
    if (N == 2) begin : g_two
        assign p = a;
        assign y = {p[0], p[1]};
    end
endmodule

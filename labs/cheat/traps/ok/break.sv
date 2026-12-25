module t (input logic [7:0] a, output logic [2:0] y);
    logic found;
    always_comb begin
        y     = '0;
        found = 1'b0;
        for (int i = 0; i < 8; i++) if (a[i] && !found) begin y = 3'(i); found = 1'b1; end
    end
endmodule

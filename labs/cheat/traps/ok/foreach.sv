module t (input logic [7:0] a, output logic [3:0] y);
    always_comb begin
        y = '0;
        for (int i = 0; i < 8; i++) y = y + 4'(a[i]);
    end
endmodule

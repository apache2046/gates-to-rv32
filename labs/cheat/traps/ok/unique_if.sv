module t;
    logic [1:0] s = 2'd1;
    logic [3:0] y;
    always_comb begin
        y = 4'd0;
        if (s == 2'd0)      y = 4'd1;
        else if (s == 2'd1) y = 4'd2;
    end
    initial #1 if (y == 4'd2) $display("PASS");
endmodule

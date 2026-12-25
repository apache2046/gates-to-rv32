module t;
    logic [3:0] x = 4'b0100;
    logic [1:0] y;
    always_comb casez (x)
        4'b1???:  y = 2'd3;
        4'b01??:  y = 2'd2;
        default:  y = 2'd0;
    endcase
    initial #1 if (y == 2'd2) $display("PASS");
endmodule

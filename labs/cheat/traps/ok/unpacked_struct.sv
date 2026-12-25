module t;
    typedef struct packed { logic [7:0] a; logic b; } pair_t;
    pair_t p;
    initial begin p.a = 8'd7; p.b = 1'b1; if (p.a == 8'd7) $display("PASS"); end
endmodule

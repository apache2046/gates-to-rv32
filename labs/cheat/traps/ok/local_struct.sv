module t (input logic [7:0] a, output logic [3:0] y);
    typedef struct packed { logic [3:0] hi; logic [3:0] lo; } pair_t;
    pair_t p;
    always_comb begin
        p = a;
        y = p.hi;
    end
endmodule

module t (input logic [63:0] x, output logic [7:0] y);
    typedef struct packed { logic [7:0] hi, lo; } pair_t;
    pair_t [3:0] m;
    pair_t       one;
    assign m   = x;
    assign one = m[2];
    assign y   = one.lo;
endmodule

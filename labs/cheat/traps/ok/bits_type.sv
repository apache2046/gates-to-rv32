module t (input logic [5:0] a, output logic [5:0] y);
    localparam int W = 6;
    typedef struct packed { logic [1:0] op; logic [3:0] rd; } ins_t;
    ins_t         i;
    logic [W-1:0] n;
    assign i = a;
    assign n = ~i;
    assign y = n;
endmodule

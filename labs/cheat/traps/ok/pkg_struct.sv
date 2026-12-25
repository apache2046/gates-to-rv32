package a;
    typedef enum logic [1:0] {ADD, SUB} op_t;
    typedef struct packed { op_t op; logic [3:0] rd; } ins_t;
endpackage
module t (input a::ins_t i, output logic y);
    assign y = (i.op == a::SUB);
endmodule

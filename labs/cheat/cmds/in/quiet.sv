module quiet (
    /* verilator lint_off UNUSEDSIGNAL */
    input  logic [7:0] a,                       // 只用低四位，高四位是故意不用的
    /* verilator lint_on UNUSEDSIGNAL */
    output logic [3:0] y
);
    assign y = a[3:0];
endmodule

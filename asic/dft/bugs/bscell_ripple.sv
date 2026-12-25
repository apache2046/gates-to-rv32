// 边界扫描单元：夹在芯片的一个引脚和内部电路之间，平时直通
module bscell (
    input  logic tck,
    input  logic capture,
    input  logic shift,
    /* verilator lint_off UNUSEDSIGNAL */
    input  logic update,
    /* verilator lint_on UNUSEDSIGNAL */
    input  logic mode,
    input  logic si,
    output logic so,
    input  logic din,
    output logic dout
);
    always_ff @(posedge tck) begin
        if (capture)    so <= din;
        else if (shift) so <= si;
    end

    assign dout = mode ? so : din;
endmodule

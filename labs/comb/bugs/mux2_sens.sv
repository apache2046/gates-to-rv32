// 二选一，1995 年的写法：always 后面要自己列出“哪些信号变了才重新算”
module mux2 (
    input  logic a,
    input  logic b,
    input  logic sel,
    output logic y
);
    always @(a or b) begin
        if (sel) y = b;
        else     y = a;
    end
endmodule

// 选择信号是 x 的时候，if、case 和 ?: 各给出什么
`timescale 1ns/1ps
module tb_xsel;
    logic       sel;
    logic [3:0] a, b, y_if, y_case, y_q;

    always_comb begin
        if (sel) y_if = b;
        else     y_if = a;
    end

    always_comb begin
        case (sel)
            1'b1:    y_case = b;
            default: y_case = a;
        endcase
    end

    assign y_q = sel ? b : a;

    initial begin
        a = 4'b0011;
        b = 4'b0101;
        $display("  a=%b b=%b", a, b);
        sel = 1'b0; #1 $display("  sel=%b    if %b    case %b    ?: %b", sel, y_if, y_case, y_q);
        sel = 1'b1; #1 $display("  sel=%b    if %b    case %b    ?: %b", sel, y_if, y_case, y_q);
        sel = 1'bx; #1 $display("  sel=%b    if %b    case %b    ?: %b", sel, y_if, y_case, y_q);
        $finish;
    end
endmodule

// 选择端 s 是 x 时，同一个二选一的四种写法各给出什么
`timescale 1ns/1ns
module tb_pick;
    logic a, b, s;
    logic y_if, y_case, y_cond, y_gate;

    always_comb
        if (s) y_if = a;
        else   y_if = b;

    always_comb
        case (s)
            1'b1:    y_case = a;
            default: y_case = b;
        endcase

    assign y_cond = s ? a : b;
    assign y_gate = (a & s) | (b & ~s);

    initial begin
        $display("s a b   if  case  ?:  门");
        s = 1'bx;
        for (int k = 0; k < 4; k++) begin
            {a, b} = 2'(k);
            #1 $display("%b %b %b   %b   %b     %b   %b", s, a, b, y_if, y_case, y_cond, y_gate);
        end
        $finish(0);
    end
endmodule

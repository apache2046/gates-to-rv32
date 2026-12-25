// 常见的 lint 警告，一个模块触发一种。make warn 逐个交给 Verilator，看它报的是不是模块名说的那一种。

module w_widthtrunc (input logic [7:0] a, output logic [3:0] y);
    assign y = a;
endmodule

module w_widthexpand (input logic [3:0] n, output logic [7:0] y);
    assign y = n;
endmodule

module w_unusedsignal (input logic [7:0] a, output logic y);
    assign y = a[0];
endmodule

module w_undriven (output logic [1:0] y);
    assign y[0] = 1'b1;
endmodule

module w_pinmissing (input logic [3:0] n, output logic hit);
    is_nine u_cmp (.n);
    assign hit = 1'b0;
endmodule

module w_implicit (input logic a, input logic b, output logic y);
    assign carry = a & b;
    assign y     = a ^ b ^ carry;
endmodule

module w_unsigned #(parameter int N = 16) (input logic [3:0] n, output logic ok);
    assign ok = (n < 4'(N));
endmodule

module w_cmpconst (input logic [3:0] n, output logic full);
    assign full = (n > 4'd15);
endmodule

module w_ascrange #(parameter int N = 1) (input logic d, output logic q);
    logic [$clog2(N)-1:0] cnt;
    assign cnt = {2{d}};
    assign q   = ^cnt;
endmodule

module w_genunnamed #(parameter int N = 4) (input logic [N-1:0] a, output logic [N-1:0] y);
    for (genvar i = 0; i < N; i++) begin
        assign y[i] = a[N-1-i];
    end
endmodule

module w_varhidden (input logic [3:0] n, output logic [3:0] y);
    always_comb begin
        logic [3:0] n;
        n = 4'd3;
        y = n;
    end
endmodule

module w_realcvt (input logic [7:0] cnt, output logic tick);
    localparam int DIV = 25e6 / 115200;
    assign tick = (32'(cnt) == DIV - 1);
endmodule

module w_blkseq (input logic clk, input logic d, output logic q);
    always_ff @(posedge clk) q = d;
endmodule

module w_latch (input logic en, input logic d, output logic q);
    always_comb if (en) q = d;
endmodule

module w_multidriven (input logic clk, input logic a, input logic b, output logic q);
    always_ff @(posedge clk) if (a) q <= 1'b1;
    always_ff @(posedge clk) if (b) q <= 1'b0;
endmodule

module w_unoptflat (input logic [3:0] a, output logic [3:0] y);
    assign y = a ^ {y[2:0], y[3]};
endmodule

module w_selrange (input logic [7:0] a, output logic y);
    assign y = a[8];
endmodule

module w_unusedparam #(parameter int W = 8) (input logic a, output logic y);
    assign y = a;
endmodule

// 上面 w_pinmissing 要用的零件，自己没有毛病
module is_nine (input logic [3:0] n, output logic hit);
    assign hit = (n == 4'd9);
endmodule

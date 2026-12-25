// 几种只差一点点的触发器，看它们放进 iCE40 之后，哪一种正好有现成的，哪一种要多用几个查找表
`timescale 1ns/1ps
/* verilator lint_off PROCASSINIT */        // 它会建议“别写初值，改用复位”。平时该听它的，这里就是要看初值

// 上电之后是 0：初值直接写在声明里
module init_0 (input logic clk, input logic d, output logic q = 1'b0);
    always_ff @(posedge clk) q <= d;
endmodule

// 上电之后是 1
module init_1 (input logic clk, input logic d, output logic q = 1'b1);
    always_ff @(posedge clk) q <= d;
endmodule

// 使能说了算：en 为 0 时，连复位也不理
module en_first (input logic clk, input logic rst, input logic en, input logic d, output logic q);
    always_ff @(posedge clk)
        if (en) begin
            if (rst) q <= 1'b0;
            else     q <= d;
        end
endmodule

// 复位说了算：不管 en 是什么，rst 为 1 就清零
module rst_first (input logic clk, input logic rst, input logic en, input logic d, output logic q);
    always_ff @(posedge clk)
        if (rst)     q <= 1'b0;
        else if (en) q <= d;
endmodule

// 下降沿触发
module negedge_ff (input logic clk, input logic d, output logic q);
    always_ff @(negedge clk) q <= d;
endmodule

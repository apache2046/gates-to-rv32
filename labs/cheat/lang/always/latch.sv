// always_latch：我就是要一只锁存器
module latch (input logic en, input logic [7:0] d, output logic [7:0] q);
    always_latch
        if (en) q = d;
endmodule

// 队列，深度由 conf.sv 里的宏决定
module queue (output int depth);
    logic [7:0] mem [`DEPTH];
    assign depth = $size(mem);
    initial for (int i = 0; i < `DEPTH; i++) mem[i] = 8'd0;
endmodule

// 同一个种子，内建的 $urandom 和自己写的 xorshift 各给出前 5 个数。换一个仿真器再跑一遍，比一比
module tb_urand;
    int unsigned rng = 32'h9E37_79B9 * 2;
    function automatic int unsigned rnd();
        rng ^= rng << 13;
        rng ^= rng >> 17;
        rng ^= rng << 5;
        return rng;
    endfunction

    int          seed = 1;
    int unsigned dummy;
    initial begin
        dummy = $urandom(seed);                 // 给 $urandom 定种子
        $write("$urandom  ");
        for (int i = 0; i < 5; i++) $write(" %08h", $urandom);
        $write("\nxorshift  ");
        for (int i = 0; i < 5; i++) $write(" %08h", rnd());
        $write("\n");
        $finish(0);
    end
endmodule

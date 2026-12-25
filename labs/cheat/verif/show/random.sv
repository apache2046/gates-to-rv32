// 随机数：同样的代码在两个仿真器里各得到什么
module show_random;
    `include "verif/rnd.svh"
    int s, n_zero, n_hit;
    function automatic string four(input logic [31:0] a, b, c, d);
        four = $sformatf("%h %h %h %h", a, b, c, d);
    endfunction
    initial begin
        $display("$urandom\t%s\t直接用：每个仿真器各有各的一串", four($urandom, $urandom, $urandom, $urandom));
        s = 7;
        void'($urandom(s));
        $display("s = 7; $urandom(s)，再 $urandom\t%s\t先用种子起头",
                 four($urandom, $urandom, $urandom, $urandom));
        seed = 32'd7;
        $display("seed = 7; rnd()\t%s\t自己写的：两边一样", four(rnd(), rnd(), rnd(), rnd()));

        // 分布：各抽一万次
        n_zero = 0;
        n_hit  = 0;
        repeat (10_000) begin
            if ($urandom_range(3) == 0) n_zero++;
            if (chance(20)) n_hit++;
        end
        $display("$urandom_range(3) == 0\t%0d%%\t0 到 3 均匀，四次里有一次", (n_zero + 50) / 100);
        $display("chance(20)\t%0d%%\t要两成", (n_hit + 50) / 100);
    end
endmodule

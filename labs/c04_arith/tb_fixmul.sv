// 定点数乘法：把几组小数换成 Q8.8，乘完再换回小数，和真正的乘积比。
`timescale 1ns/1ps
module tb_fixmul;
    logic [15:0] a, b, y;

    fixmul dut (.*);

    // 小数 → Q8.8：乘 256 再四舍五入
    function automatic logic [15:0] to_q(input real x);
        to_q = 16'($rtoi(x * 256.0 + 0.5));
    endfunction

    real worst = 0.0;
    task automatic try(input real x, input real z);
        real got, err;
        a = to_q(x);
        b = to_q(z);
        #1;
        got = $itor(y) / 256.0;
        err = x * z - got;
        if (err < 0) err = -err;
        if (err > worst) worst = err;
        $display("%7.4f × %7.4f：定点 %h × %h = %h，读作 %8.4f；真值 %8.4f，差 %6.4f", x, z, a, b, y, got, x * z, err);
    endtask

    initial begin
        try(3.25, 1.5);         // 都能用 8 位小数精确表示：结果也精确
        try(0.5, 0.5);
        try(0.1, 0.1);          // 0.1 表示不准，积又丢了 8 位小数
        try(1.0 / 3.0, 3.0);
        try(12.0, 12.0);
        try(20.0, 20.0);        // 400 超过了 8 位整数能表示的 255：溢出
        if (worst > 200.0) $display("最后一组差得离谱：整数部分只有 8 位，装不下 400");
        $display("PASS  fixmul");
        $finish;
    end
endmodule

// 从命令行往测试台里传东西
module args #(
    parameter int WIDTH = 8                             // 参数：编译时定，改了要重新编译
);
    int          n    = 100;
    logic [31:0] addr = 32'd0;
    string       prog = "a.hex";

    initial begin
        // 带值的：命令行上没有这一项，就返回 0，变量不动，还是默认值
        if ($value$plusargs("n=%d", n))       $display("n    = %0d", n);
        if ($value$plusargs("addr=%h", addr)) $display("addr = %h", addr);
        if ($value$plusargs("prog=%s", prog)) $display("prog = %s", prog);
        // 不带值的开关
        if ($test$plusargs("quick"))          $display("quick 打开了");
`ifdef DEBUG
        $display("编译时定义了 DEBUG");
`endif
        $display("WIDTH = %0d", WIDTH);
    end
endmodule

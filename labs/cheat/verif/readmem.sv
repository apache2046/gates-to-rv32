// 把 +f= 指定的文件读进 8 个字的存储器，再全部打印出来
module readmem;
    logic [31:0] mem [8];
    string       f;
    initial begin
        if (!$value$plusargs("f=%s", f)) $fatal(1, "用 +f= 指定文件");
        $readmemh(f, mem);
        $write("内容");
        for (int i = 0; i < 8; i++) $write(" %h", mem[i]);
        $write("\n");
        $finish(0);
    end
endmodule

// 读写文件：文本一行一条记录；存储器的内容整块写出去、整块读回来
module files;
    int          fd, a, b, n;
    string       op, line;
    logic [31:0] mem [4], back [4];

    initial begin
        // 写："w" 重新写，"a" 接在后面，"r" 读。打不开时得到 0
        fd = $fopen("build/ops.txt", "w");
        if (fd == 0) $fatal(1, "打不开 build/ops.txt：目录不存在？");
        for (int i = 1; i <= 3; i++) $fdisplay(fd, "add %0d %0d", i, 10 * i);
        $fclose(fd);                                    // 不关，内容可能还没真正写进去

        // 读：$fscanf 返回读到了几项，读到末尾就不是 3 了
        fd = $fopen("build/ops.txt", "r");
        while ($fscanf(fd, "%s %d %d", op, a, b) == 3) $display("%s：%0d + %0d", op, a, b);
        $fclose(fd);

        // 一行一行读，再用 $sscanf 拆：格式不整齐的文件用这个
        fd = $fopen("build/ops.txt", "r");
        n  = 0;
        while ($fgets(line, fd) != 0)
            if ($sscanf(line, "add %d %d", a, b) == 2) n++;
        $fclose(fd);
        $display("$fgets 循环读到 %0d 行", n);

        // 常见的错：$feof 要等到读过了头才变成 1，最后会多转一圈
        fd = $fopen("build/ops.txt", "r");
        n  = 0;
        while ($feof(fd) == 0) begin
            void'($fgets(line, fd));
            n++;
        end
        $fclose(fd);
        $display("$feof 循环转了 %0d 圈", n);

        // 存储器：写成十六进制文本，再读回来
        for (int i = 0; i < 4; i++) mem[i] = 32'h1111_1111 * (i + 1);
        $writememh("build/mem.hex", mem);
        $readmemh("build/mem.hex", back);
        for (int i = 0; i < 4; i++)
            if (back[i] !== mem[i]) $fatal(1, "FAIL  files：第 %0d 个字不一样", i);
        $display("PASS  files");
        $finish(0);
    end
endmodule

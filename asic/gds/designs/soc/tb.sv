// 小计算机的测试台：先把程序一个字节一个字节送进去，再放开处理器，收它输出的字符。
//   +prog=文件   每行一个 32 位十六进制数，默认是 ../rv32/prog.hex
//   +vcd=文件    写波形
`timescale 1ns/1ps
`ifndef HALF
`define HALF 10
`endif
module tb;
    logic       clk = 1'b0, clk_mem = 1'b0;
    logic       rst = 1'b1, load = 1'b1, ld_valid = 1'b0;
    logic [7:0] ld_byte = 8'd0;
    logic       out_valid, halt;
    logic [7:0] out_byte;

    soc_top dut (.*);
    defparam dut.u_ram.VERBOSE = 0;                    // SRAM 模型默认每次读写都打印一行

    // 两个时钟：clk_mem 在周期的 52.5% 处上升，62.5% 处下降（和 soc.sdc 里写的一样）。
    // 先低半个周期再开始：一上来就跳，时钟树上会挤出一个半纳秒的窄脉冲
    initial begin
        #(1.0 * `HALF);
        forever begin
            clk = 1'b1;
            #(1.0  * `HALF) clk     = 1'b0;
            #(0.05 * `HALF) clk_mem = 1'b1;
            #(0.2  * `HALF) clk_mem = 1'b0;
            #(0.75 * `HALF);
        end
    end

    // 等一个时钟沿，再过 2 ns 才改输入：soc.sdc 答应过，输入在时钟沿之后 4 ns 之内到
    task tick;
        @(posedge clk);
        #(0.2 * `HALF);
    endtask

`ifdef SDF_FILE
    initial $sdf_annotate(`SDF_FILE, dut);
`endif

    string       prog_file, vcd_file;
    logic [31:0] prog [256];
    logic [31:0] word;
    int          fd, n = 0, cycles = 0, chars = 0;
    logic [31:0] sum = 32'd0;

    initial begin
        if (!$value$plusargs("prog=%s", prog_file)) $fatal(1, "用 +prog=文件 指定程序");
        fd = $fopen(prog_file, "r");
        if (fd == 0) $fatal(1, "打不开 %s", prog_file);
        while ($fscanf(fd, "%h", word) == 1) prog[n++] = word;
        $fclose(fd);
        if ($value$plusargs("vcd=%s", vcd_file)) begin
            $dumpfile(vcd_file);
            $dumpvars(2, tb);
        end
        repeat (4) tick;
        rst = 1'b0;
        for (int i = 0; i < 4 * n; i++) begin
            ld_byte  = prog[i / 4][8 * (i % 4) +: 8];
            ld_valid = 1'b1;
            tick;
        end
        ld_valid = 1'b0;
        tick;
        load = 1'b0;
        $display("装好 %0d 个字，处理器开始运行", n);
    end

    always @(negedge clk) if (!load) begin
        cycles++;
        if (^{out_valid, halt} === 1'bx) begin
            $display("FAIL  第 %0d 拍：输出里有 x（out_valid = %b，halt = %b）", cycles, out_valid, halt);
            $finish;
        end
        if (out_valid) begin
            $write("%c", out_byte);
            chars++;
            sum = {sum[26:0], sum[31:27]} ^ {24'd0, out_byte};
        end
        if (halt) begin
            $display("停机：%0d 拍，输出 %0d 个字符，校验和 %h", cycles, chars, sum);
            if (chars == 16) $display("PASS  程序跑完");
            else             $display("FAIL  应当输出 16 个字符");
            $finish;
        end
        if (cycles > 5000) begin
            $display("FAIL  5000 拍还没有停机");
            $finish;
        end
    end
endmodule

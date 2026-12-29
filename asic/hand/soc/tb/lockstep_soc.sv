// 整台小计算机并排跑：左边是课程原来的 RTL（soc_top），右边是布完线的门级网表（soc_gate），各带一块自己的 SRAM。
// 先把程序一个字节一个字节装进去（装的过程也在比），再放开处理器。每个周期比两次：
//   · 存储器时钟上升的那一刻，比 SRAM 的每一只输入脚：这台机器对外只有几根线，光看它们，错了也看不出来
//   · 周期结束以前，比芯片的输出脚
//   +hex=文件    程序，只取前 256 个字，不够的补 0
//   +max=N       处理器最多跑多少个周期（默认 3000；程序不一定会停，跑满了也算数）
`timescale 1ns/1ps
module lockstep_soc;
    logic       clk = 1'b0, clk_mem = 1'b0, rst = 1'b1, load = 1'b1, ld_valid = 1'b0;
    logic [7:0] ld_byte = 8'd0;
    logic       ov, ov2, halt, halt2;
    logic [7:0] ob, ob2;

    soc_top  left  (.clk, .clk_mem, .rst, .load, .ld_valid, .ld_byte, .out_valid (ov),  .out_byte (ob),  .halt (halt));
    soc_gate right (.clk, .clk_mem, .rst, .load, .ld_valid, .ld_byte, .out_valid (ov2), .out_byte (ob2), .halt (halt2));
    defparam left.u_ram.VERBOSE = 0;
    defparam right.u_ram.VERBOSE = 0;

    initial forever begin
        #10 clk = 1'b1;
        #10 clk = 1'b0;
        #0.5 clk_mem = 1'b1;
        #2 clk_mem = 1'b0;
        #7.5;
    end

    int cycles = 0, compared = 0, skipped = 0, max = 3000, tail = 0;
    logic running = 1'b0;

    // 左边是 x 的位不算数，只数出来有多少次
    function automatic logic differ(input logic [31:0] a, b);
        differ = |(a ^ b) === 1'b1;
        if (^a === 1'bx) skipped++;
        compared++;
    endfunction

    logic bad0, bad1, bad2;
    logic [31:0] m;
    assign m = {{8{left.u_ram.wmask0[3]}}, {8{left.u_ram.wmask0[2]}}, {8{left.u_ram.wmask0[1]}}, {8{left.u_ram.wmask0[0]}}};
    always @(posedge clk_mem) if (!rst) begin
        bad0 = differ({30'd0, left.u_ram.csb0, left.u_ram.csb1}, {30'd0, right.u_ram.csb0, right.u_ram.csb1})
               || (left.u_ram.csb1 === 1'b0 && differ({24'd0, left.u_ram.addr1}, {24'd0, right.u_ram.addr1}));
        bad1 = left.u_ram.csb0 === 1'b0 && differ({19'd0, left.u_ram.web0, left.u_ram.web0 ? 4'd0 : left.u_ram.wmask0, left.u_ram.addr0},
                                                  {19'd0, right.u_ram.web0, right.u_ram.web0 ? 4'd0 : right.u_ram.wmask0, right.u_ram.addr0});
        bad2 = left.u_ram.csb0 === 1'b0 && left.u_ram.web0 === 1'b0 && differ(left.u_ram.din0 & m, right.u_ram.din0 & m);
        if (bad0 || bad1 || bad2) begin
            $display("FAIL  第 %0d 个周期 SRAM 的脚不一样：片选 %b%b %b%b，写 %b %b，地址 %h %h，取指 %h %h，数据 %h %h", cycles,
                     left.u_ram.csb0, left.u_ram.csb1, right.u_ram.csb0, right.u_ram.csb1, left.u_ram.web0, right.u_ram.web0,
                     left.u_ram.addr0, right.u_ram.addr0, left.u_ram.addr1, right.u_ram.addr1, left.u_ram.din0, right.u_ram.din0);
            $finish;
        end
    end

    always @(posedge clk) if (!rst) begin
        cycles++;
        if (differ({30'd0, ov, halt}, {30'd0, ov2, halt2}) || (ov === 1'b1 && differ({24'd0, ob}, {24'd0, ob2}))) begin
            $display("FAIL  第 %0d 个周期输出不一样：out_valid %b %b，out_byte %h %h，halt %b %b", cycles, ov, ov2, ob, ob2, halt, halt2);
            $finish;
        end
        if (running && (halt === 1'b1 || tail != 0)) tail++;
        if (tail == 8 || (running && cycles >= 1040 + max)) begin
            $display("PASS  %0d 个周期，比了 %0d 次，左边有 x 而没有比的 %0d 次%s", cycles, compared, skipped, tail == 8 ? "，停机" : "");
            $finish;
        end
    end

    string       hex;
    logic [31:0] prog [256];
    logic [31:0] w;
    int          fd, n = 0;
    initial begin
        for (int i = 0; i < 256; i++) prog[i] = 32'd0;
        if (!$value$plusargs("hex=%s", hex)) $fatal(1, "用 +hex=文件 指定程序");
        void'($value$plusargs("max=%d", max));
        fd = $fopen(hex, "r");
        if (fd == 0) $fatal(1, "打不开 %s", hex);
        while (n < 256 && $fscanf(fd, "%h", w) == 1) prog[n++] = w;
        $fclose(fd);
        repeat (4) @(negedge clk);
        rst = 1'b0;
        for (int i = 0; i < 1024; i++) begin
            ld_byte  = prog[i / 4][8 * (i % 4) +: 8];
            ld_valid = 1'b1;
            @(negedge clk);
            if (i % 100 == 99) begin            // 偶尔歇一拍：使能没有时，拼字的寄存器不许动
                ld_valid = 1'b0;
                @(negedge clk);
            end
        end
        ld_valid = 1'b0;
        repeat (3) @(negedge clk);
        load    = 1'b0;
        running = 1'b1;
    end
endmodule

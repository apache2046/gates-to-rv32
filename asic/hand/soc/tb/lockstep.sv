// 并排跑：左边是课程原来的 RTL（rv32_top），右边是改过的 RTL 或者布线以后的门级网表（rv32_gate）。
// 同一个程序、同样的中断，每个周期结束以前把两边的引脚比一遍：地址、读写、写的数据、停机。差一位就停下报错。
//   +hex=文件    程序，每行一个 32 位十六进制数，从地址 0 装起
//   +irq=N       每 N 个周期请求一次定时器中断，原来的核响应了才撤掉
//   +max=N       最多跑多少个周期（默认 100000）
// 取指地址只比到字（最低两位存储器不看）：跳到没对齐的地址时，原来的核会把那两位送出来一个周期，手工的核恒为 0。
// 门级模型的初值全是 0，RTL 的初值是 x：左边是 x 的位不比，只数出来有多少次。
`timescale 1ns/1ps
module lockstep;
    localparam int WORDS = 16384;                       // 64 KiB
    logic        clk = 1'b0, rst = 1'b1;
    logic        irq_software = 1'b0, irq_timer = 1'b0, irq_external = 1'b0;
    logic [31:0] ia, id, da, dw, dr, ia2, id2, da2, dw2, dr2;
    logic [3:0]  ws, ws2;
    logic        re, re2, halt, halt2;

    rv32_top left (
        .clk, .rst, .imem_addr (ia), .imem_rdata (id), .dmem_addr (da), .dmem_re (re), .dmem_wdata (dw), .dmem_wstrb (ws),
        .dmem_rdata (dr), .irq_software, .irq_timer, .irq_external, .halt (halt)
    );
    rv32_gate right (
        .clk, .rst, .imem_addr (ia2), .imem_rdata (id2), .dmem_addr (da2), .dmem_re (re2), .dmem_wdata (dw2), .dmem_wstrb (ws2),
        .dmem_rdata (dr2), .irq_software, .irq_timer, .irq_external, .halt (halt2)
    );
`ifdef SDF_FILE
    initial $sdf_annotate(`SDF_FILE, right);
`endif

    logic [31:0] mem [WORDS];
    assign id  = mem[ia[15:2]];
    assign id2 = mem[ia2[15:2]];
    // mem 要写在 assign 的右边，不能藏进函数里：函数里读了什么，assign 是不知道的，存储器变了它不会重算
    assign dr  = (da[31:16] == 16'd0)  ? mem[da[15:2]]  : (da == 32'h1000_0004)  ? 32'h0000_6000 : 32'd0;
    assign dr2 = (da2[31:16] == 16'd0) ? mem[da2[15:2]] : (da2 == 32'h1000_0004) ? 32'h0000_6000 : 32'd0;

    int cycles = 0, irqs = 0, every = 0, max = 100000, skipped = 0, compared = 0, tail = 0;
`ifndef HALF
`define HALF 5
`endif
    initial forever #(`HALF) clk = ~clk;

    // 左边是 x 的位不算数
    function automatic logic differ(input logic [31:0] a, b, mask);
        differ = |((a ^ b) & mask) === 1'b1;
        if (^(a & mask) === 1'bx) skipped++;
        compared++;
    endfunction

    string hex;
    int    fd, n = 0;
    logic [31:0] w, wmask;
    initial begin
        for (int i = 0; i < WORDS; i++) mem[i] = 32'd0;
        if (!$value$plusargs("hex=%s", hex)) $fatal(1, "用 +hex=文件 指定程序");
        void'($value$plusargs("irq=%d", every));
        void'($value$plusargs("max=%d", max));
        fd = $fopen(hex, "r");
        if (fd == 0) $fatal(1, "打不开 %s", hex);
        while ($fscanf(fd, "%h", w) == 1) mem[n++] = w;
        $fclose(fd);
        repeat (4) @(posedge clk);
        @(negedge clk) rst = 1'b0;
    end

    assign wmask = {{8{ws[3]}}, {8{ws[2]}}, {8{ws[1]}}, {8{ws[0]}}};
    logic bad;
    always @(posedge clk) if (!rst) begin
        cycles++;
        bad = differ(ia, ia2, 32'hFFFF_FFFC) || differ({26'd0, halt, re, ws}, {26'd0, halt2, re2, ws2}, '1)
              || ((re || ws != 4'd0) && differ(da, da2, '1)) || (ws != 4'd0 && differ(dw, dw2, wmask));
        if (bad) begin
            $display("FAIL  第 %0d 个周期两边不一样：取指 %h %h，访存地址 %h %h，读 %b %b，写 %b %b，数据 %h %h，停机 %b %b",
                     cycles, ia, ia2, da, da2, re, re2, ws, ws2, dw, dw2, halt, halt2);
            $finish;
        end
        for (int i = 0; i < 4; i++) if (ws[i] && da[31:16] == 16'd0) mem[da[15:2]][8*i +: 8] <= dw[8*i +: 8];
        // 中断：请求了就一直拉着，等左边响应
        if (every != 0 && cycles % every == 0) irq_timer <= 1'b1;
        else if (left.u_core.take_irq) begin
            irq_timer <= 1'b0;
            irqs++;
        end
        if (halt || (ws == 4'b1111 && da == 32'h0010_0000)) tail = 1;
        else if (tail != 0) tail++;
        if (tail == 8 || cycles >= max) begin
            $display("%s  %0d 个周期，比了 %0d 次，中断 %0d 次，左边有 x 而没有比的 %0d 次", tail == 8 ? "PASS" : "TIMEOUT", cycles, compared, irqs, skipped);
            $finish;
        end
    end
endmodule

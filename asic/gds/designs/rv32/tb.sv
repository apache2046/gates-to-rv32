// 处理器版图的测试台：RTL、布线后的门级网表、加上版图延迟的门级网表，用的是同一份。
//   +prog=文件   要运行的程序（每行一个 32 位十六进制数），默认是同一个目录里的 prog.hex
//   +vcd=文件    写波形，只有端口；再加 +all 就写芯片里的每一条线
//   +max=N       最多跑多少拍
// 存储器在芯片外面：地址到了之后 MEM_NS 纳秒，数据才出来。
`timescale 1ns/1ps
`ifndef HALF
`define HALF 10
`endif
`ifndef MEM_NS
`define MEM_NS 4
`endif
module tb;
    localparam int WORDS = 4096;                       // 16 KiB

    logic        clk = 1'b0;
    logic        rst = 1'b1;
    logic [31:0] imem_addr, imem_rdata;
    logic [31:0] dmem_addr, dmem_wdata, dmem_rdata;
    logic [3:0]  dmem_wstrb;
    logic        dmem_re;
    logic        irq_software = 1'b0, irq_timer = 1'b0, irq_external = 1'b0;
    logic        halt;

    rv32_top dut (.*);

    always #`HALF clk = ~clk;

`ifdef SDF_FILE
    initial $sdf_annotate(`SDF_FILE, dut);
`endif

    // ── 存储器：两个读口，一个按字节写的写口 ──
    logic [31:0] mem [WORDS];
    assign #`MEM_NS imem_rdata = mem[imem_addr[13:2]];
    assign #`MEM_NS dmem_rdata = mem[dmem_addr[13:2]];

    always @(posedge clk) if (!rst) begin
        if (dmem_addr[31:14] == 18'd0) begin
            for (int i = 0; i < 4; i++)
                if (dmem_wstrb[i]) mem[dmem_addr[13:2]][8*i +: 8] <= dmem_wdata[8*i +: 8];
        end else if (dmem_addr == 32'h1000_0000 && dmem_wstrb[0]) begin
            $write("%c", dmem_wdata[7:0]);             // 串口：写进来的字节当作字符打印
        end
    end

    // ── 运行 ──
    string       prog_file, vcd_file;
    int          fd, n = 0, cycles = 0, max_cycles = 20000;
    logic [31:0] word, sum;

    initial begin
        for (int i = 0; i < WORDS; i++) mem[i] = 32'd0;
        if (!$value$plusargs("prog=%s", prog_file)) $fatal(1, "用 +prog=文件 指定程序");
        void'($value$plusargs("max=%d", max_cycles));
        fd = $fopen(prog_file, "r");
        if (fd == 0) $fatal(1, "打不开 %s", prog_file);
        while ($fscanf(fd, "%h", word) == 1) mem[n++] = word;
        $fclose(fd);
        if ($value$plusargs("vcd=%s", vcd_file)) begin
            $dumpfile(vcd_file);
            if ($test$plusargs("all")) $dumpvars(0, tb.dut);        // 芯片里的每一条线：算功耗用，文件很大
            else                       $dumpvars(1, tb);
        end
        repeat (4) @(posedge clk);                     // 复位按够四拍：流水线每一级都要轮到
        @(negedge clk) rst = 1'b0;
    end

    always @(posedge clk) if (!rst) begin
        cycles++;
        if (^{imem_addr, dmem_wstrb, halt} === 1'bx) begin
            $display("FAIL  第 %0d 拍：输出里有 x（imem_addr = %h，dmem_wstrb = %b，halt = %b）", cycles, imem_addr, dmem_wstrb, halt);
            $finish;
        end else if (halt) begin
            sum = 32'd0;                               // 整片存储器的校验和：几种跑法应当一字不差
            for (int i = 0; i < WORDS; i++) sum = {sum[30:0], sum[31]} ^ mem[i];
            $display("停机：%0d 拍，存储器校验和 %h", cycles, sum);
            $display("PASS  程序跑完");
            $finish;
        end else if (cycles >= max_cycles) begin
            $display("FAIL  %0d 拍还没有停机，imem_addr = %h", cycles, imem_addr);
            $finish;
        end
    end
endmodule

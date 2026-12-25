// 处理器的测试台，给功耗分析用：里面装的可以是 RTL，也可以是综合出来的门级网表（模块名都是 synth_top）。
// 跑一个程序，把每一根线的变化记进 VCD，交给 OpenSTA 去算功耗。
//   +hex=文件    程序，每行一个 32 位的十六进制数
//   +vcd=文件    波形；只记处理器里面的线，从第 skip 个周期开始，记 max 个周期
//   +skip=N  +max=N   默认 0 和 2000
//   +sdf=文件    给每个单元填上它自己的延迟（编译时要加 -gspecify）；不给就是零延迟
//   +half=N      半个时钟周期，单位 ns，默认 10
//   +regs=文件   停机时把写进存储器的结果区（0x3000 起的 64 个字）存下来，和模拟器核对
`timescale 1ns/1ps
module tb_gl;
    logic        clk = 1'b0, rst = 1'b1;
    logic        halt, illegal;
    logic [31:0] mem [16384];

`ifdef ONE_PORT
    logic        mem_valid, mem_ready;
    logic [31:0] mem_addr, mem_wdata, mem_rdata;
    logic [3:0]  mem_wstrb;
    assign #1 mem_ready = mem_valid;                         // 存储器的读延迟：地址变了 1 ns 之后数据才变
    assign #1 mem_rdata = mem[mem_addr[15:2]];
    wire [31:0] d_addr = mem_addr, d_wdata = mem_wdata;
    wire [3:0]  d_wstrb = mem_valid ? mem_wstrb : 4'b0000;
`else
    logic [31:0] imem_addr, imem_rdata, dmem_addr, dmem_wdata, dmem_rdata;
    logic [3:0]  dmem_wstrb;
    logic        dmem_re;
    assign #1 imem_rdata = mem[imem_addr[15:2]];
    assign #1 dmem_rdata = dmem_re ? mem[dmem_addr[15:2]] : 32'd0;
    wire [31:0] d_addr = dmem_addr, d_wdata = dmem_wdata;
    wire [3:0]  d_wstrb = dmem_wstrb;
`endif
`ifdef TRAPS
    logic        irq_software = 1'b0, irq_timer = 1'b0, irq_external = 1'b0;
    logic [63:0] mtime = 64'd0;
`endif

    synth_top dut (.*);

    int    half = 10, skip = 0, max_cycles = 2000, cycles = 0;
    string hex_file, vcd_file, sdf_file, regs_file;
    int    f, nwords = 0;
    logic [31:0] word;

    always @(posedge clk) begin                              // 写存储器；晚 100 ps，免得和处理器抢同一个沿
        for (int i = 0; i < 4; i++) if (d_wstrb[i] === 1'b1) mem[d_addr[15:2]][8*i +: 8] <= #0.1 d_wdata[8*i +: 8];
    end

    initial begin
        void'($value$plusargs("half=%d", half));
        void'($value$plusargs("skip=%d", skip));
        void'($value$plusargs("max=%d", max_cycles));
        for (int i = 0; i < 16384; i++) mem[i] = 32'd0;
        if (!$value$plusargs("hex=%s", hex_file)) $fatal(1, "用 +hex=文件 指定要运行的程序");
        f = $fopen(hex_file, "r");
        if (f == 0) $fatal(1, "打不开 %s", hex_file);
        while ($fscanf(f, "%h", word) == 1) begin mem[nwords] = word; nwords++; end
        $fclose(f);
        if ($value$plusargs("sdf=%s", sdf_file)) $sdf_annotate(sdf_file, dut);
        repeat (3) begin #half clk = 1'b1; #half clk = 1'b0; end
        #1 rst = 1'b0;                                       // 时钟为 0 的时候撤掉复位
        #(half - 1);
        while (cycles < skip + max_cycles && halt !== 1'b1 && illegal !== 1'b1) begin
            if (cycles == skip && $value$plusargs("vcd=%s", vcd_file)) begin
                $dumpfile(vcd_file);
                $dumpvars(`DEPTH, dut);
            end
            clk = 1'b1;
            #half clk = 1'b0;
            #half cycles++;
        end
        if (illegal === 1'b1) $fatal(1, "遇到了不认识的指令");
        if (halt === 1'b1) $display("停机，共 %0d 个周期", cycles);
        else               $display("时间到，共 %0d 个周期", cycles);
        if ($value$plusargs("regs=%s", regs_file)) begin
            f = $fopen(regs_file, "w");
            for (int i = 0; i < 64; i++) $fdisplay(f, "%08x", mem[14'h0C00 + i]);
            $fclose(f);
        end
        $finish(0);
    end
endmodule

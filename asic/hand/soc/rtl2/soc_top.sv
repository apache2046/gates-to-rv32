// 和 asic/gds/designs/soc/soc_top.sv 一样，只有两处带使能的寄存器换成了时钟门控的写法。
// 一台能独立工作的小计算机：处理器 + 1 KB 存储器（一块现成的 SRAM 宏）+ 装程序的口 + 输出字符的口。
//
//   load = 1   处理器停在复位里。ld_valid 有效的每一拍收下 ld_byte 一个字节，低字节在前，每满四个写进存储器的下一个字
//   load = 0   处理器从地址 0 开始运行。往 0x1000_0000 写一个字节，就在 out_byte 上出现一拍（out_valid = 1）
//
// 这块 SRAM 是同步的：时钟上升沿记下地址，下降沿之后数据才出来；而处理器要求同一拍里给地址、拿数据。
// 办法是让存储器的时钟比处理器的晚小半拍。一个周期 20 ns 里：
//        0 ns   clk 上升      处理器的寄存器翻转，地址从触发器出发
//       10.5 ns clk_mem 上升  地址已经到了，SRAM 把它记下来，开始读
//       12.5 ns clk_mem 下降  数据从 SRAM 出来，往处理器走
//       20 ns   clk 上升      处理器收下数据
// 两个时钟都由芯片外面给，频率相同、相位固定。
module soc_top (
    input  logic       clk,
    input  logic       clk_mem,
    input  logic       rst,
    // 装程序
    input  logic       load,
    input  logic       ld_valid,
    input  logic [7:0] ld_byte,
    // 输出
    output logic       out_valid,
    output logic [7:0] out_byte,
    output logic       halt
);
    // ── 处理器 ──
    logic        core_rst;
    logic [31:0] imem_addr, imem_rdata, dmem_addr, dmem_wdata, dmem_rdata;
    logic [3:0]  dmem_wstrb;
    logic        dmem_re;

    always_ff @(posedge clk) core_rst <= rst || load;

    rv32_top u_cpu (
        .clk, .rst (core_rst),
        .imem_addr, .imem_rdata,
        .dmem_addr, .dmem_re, .dmem_wdata, .dmem_wstrb, .dmem_rdata,
        .irq_software (1'b0), .irq_timer (1'b0), .irq_external (1'b0),
        .halt
    );

    // ── 装程序：四个字节拼成一个字 ──
    // 拼好的字和写信号都从触发器出来，稳稳地占满一整拍：SRAM 要到这一拍的第 10.5 ns 才来取
    logic [31:0] ld_word;
    logic [1:0]  ld_cnt;                           // 这个字收到第几个字节了
    logic [7:0]  ld_addr;                          // 正要写的字
    logic        ld_write;

    always_ff @(posedge clk) begin
        if (rst) begin
            ld_cnt   <= 2'd0;
            ld_addr  <= 8'd0;
            ld_write <= 1'b0;
        end else begin
            ld_write <= load && ld_valid && (ld_cnt == 2'd3);
            if (load && ld_valid) ld_cnt  <= ld_cnt + 2'd1;
            if (ld_write)         ld_addr <= ld_addr + 8'd1;
        end
    end
    gated_reg #(32) u_word (.clk, .en (ld_valid), .d ({ld_byte, ld_word[31:8]}), .q (ld_word));

    // ── 地址译码：最低的 1 KB 是存储器，0x1000_0000 是输出口，别处读出 0 ──
    logic in_ram, in_out;
    assign in_ram = (dmem_addr[31:10] == 22'd0);
    assign in_out = (dmem_addr == 32'h1000_0000);

    always_ff @(posedge clk) begin
        out_valid <= !core_rst && in_out && dmem_wstrb[0];
    end
    gated_reg #(8) u_byte (.clk, .en (in_out && dmem_wstrb[0]), .d (dmem_wdata[7:0]), .q (out_byte));

    // ── 存储器：0 号口可读可写，给数据和装程序用；1 号口只读，给取指用。片选、写使能都是低有效 ──
    logic [31:0] ram_rdata;
    logic        ram_we, ram_en;
    logic [3:0]  ram_mask;
    logic [7:0]  ram_addr;
    logic [31:0] ram_wdata;

    assign ram_we    = load ? ld_write : (in_ram && dmem_wstrb != 4'd0);
    assign ram_en    = load ? ld_write : (in_ram && (dmem_re || dmem_wstrb != 4'd0));
    assign ram_mask  = load ? 4'b1111 : dmem_wstrb;
    assign ram_addr  = load ? ld_addr : dmem_addr[9:2];
    assign ram_wdata = load ? ld_word : dmem_wdata;
    assign dmem_rdata = in_ram ? ram_rdata : 32'd0;

    sky130_sram_1kbyte_1rw1r_32x256_8 u_ram (
        .clk0 (clk_mem), .csb0 (!ram_en), .web0 (!ram_we), .wmask0 (ram_mask), .addr0 (ram_addr), .din0 (ram_wdata), .dout0 (ram_rdata),
        .clk1 (clk_mem), .csb1 (core_rst), .addr1 (imem_addr[9:2]), .dout1 (imem_rdata)
    );
    // 取指只看 1 KB 以内的地址：高位不管，程序跑出去就绕回来；最低两位总是 0
    logic unused;
    assign unused = &{1'b0, imem_addr[31:10], imem_addr[1:0]};
endmodule

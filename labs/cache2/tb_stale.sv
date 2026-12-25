// 两种“cache 里那份是旧的”：刚写好的指令取不到；设备的寄存器变了却看不见。
// 上一章的 icache_dm 管取指，这一章的 dcache_wb 管读写，中间是同一块内存。
`timescale 1ns/1ps
module tb_stale;
    localparam int WORDS = 4;
    logic clk = 1'b0, rst, i_rst;
    always #5 clk = ~clk;

    logic [31:0] mem [1024];                            // 0x8000_0000 起的 4 KB
    logic        i_req, i_ready, i_valid, im_req, im_ack, im_rvalid, i_miss;
    logic [31:2] i_addr;
    logic [31:0] i_rdata, im_addr, im_rdata;
    icache_dm icache (.clk, .rst (i_rst), .req (i_req), .addr (i_addr), .ready (i_ready), .valid (i_valid), .rdata (i_rdata),
                      .mem_req (im_req), .mem_addr (im_addr), .mem_ack (im_ack), .mem_rvalid (im_rvalid), .mem_rdata (im_rdata), .miss (i_miss));
    logic        d_req, d_we, d_ready, d_valid, dm_req, dm_we, dm_ack, dm_rvalid, dm_wvalid, dm_wready, d_miss, d_wb;
    logic [31:2] d_addr;
    logic [31:0] d_wdata, d_rdata, dm_addr, dm_rdata, dm_wdata;
    dcache_wb dcache (.clk, .rst, .req (d_req), .we (d_we), .addr (d_addr), .wstrb (4'b1111), .wdata (d_wdata), .ready (d_ready),
                      .valid (d_valid), .rdata (d_rdata), .mem_req (dm_req), .mem_we (dm_we), .mem_addr (dm_addr), .mem_ack (dm_ack),
                      .mem_rvalid (dm_rvalid), .mem_rdata (dm_rdata), .mem_wvalid (dm_wvalid), .mem_wready (dm_wready),
                      .mem_wdata (dm_wdata), .miss (d_miss), .writeback (d_wb));

    // 内存：两个口，都是马上接受、马上开始送
    int   i_beat = WORDS, d_beat = WORDS;
    logic d_write = 1'b0;
    logic [9:0] i_at, d_at;
    always @(posedge clk) if (dm_wvalid && dm_wready) begin mem[d_at + 10'(d_beat)] <= dm_wdata; d_beat <= d_beat + 1; end
    always @(negedge clk) begin
        im_ack = 1'b0; im_rvalid = 1'b0; dm_ack = 1'b0; dm_rvalid = 1'b0;
        if (i_beat < WORDS) begin im_rvalid = 1'b1; im_rdata = mem[i_at + 10'(i_beat)]; i_beat++; end
        else if (im_req === 1'b1) begin im_ack = 1'b1; i_at = im_addr[11:2]; i_beat = 0; end
        dm_wready = d_write && d_beat < WORDS;
        if (!d_write && d_beat < WORDS) begin dm_rvalid = 1'b1; dm_rdata = mem[d_at + 10'(d_beat)]; d_beat++; end
        else if (dm_req === 1'b1 && d_beat >= WORDS) begin dm_ack = 1'b1; d_write = dm_we; d_at = dm_addr[11:2]; d_beat = 0; end
    end

    task automatic fetch(input logic [31:0] a, output logic [31:0] q);
        @(negedge clk) i_req = 1'b1;
        i_addr = a[31:2];
        @(posedge clk);
        while (!i_ready) @(posedge clk);
        @(negedge clk) i_req = 1'b0;
        while (!i_valid) @(negedge clk);
        q = i_rdata;
    endtask
    task automatic access(input bit w, input logic [31:0] a, input logic [31:0] d, output logic [31:0] q);
        @(negedge clk) d_req = 1'b1;
        d_we = w; d_addr = a[31:2]; d_wdata = d;
        @(posedge clk);
        while (!d_ready) @(posedge clk);
        @(negedge clk) d_req = 1'b0;
        while (!d_valid) @(negedge clk);
        q = d_rdata;
    endtask
    task automatic drop_icache();                       // 整个作废：这份 cache 只能靠复位来做
        @(negedge clk) i_rst = 1'b1;
        @(negedge clk) i_rst = 1'b0;
    endtask

    localparam logic [31:0] CODE = 32'h8000_0100, FLAG = 32'h8000_0200;
    localparam logic [31:0] OLD = 32'h0000_0013, NEW = 32'h02A0_0513;      // nop；li a0, 42
    logic [31:0] q, junk;
    int          seen;
    task automatic expect_word(input string what, input logic [31:0] want);
        if (q === NEW) $display("  %s：%h，新的", what, q);
        else           $display("  %s：%h，旧的", what, q);
        if (q !== want) $fatal(1, "和预想的不一样，应当是 %h", want);
    endtask
    initial begin
        for (int i = 0; i < 1024; i++) mem[i] = OLD;
        mem[FLAG[11:2]] = 32'd0;
        i_req = 1'b0; d_req = 1'b0; d_we = 1'b0; i_addr = '0; d_addr = '0; d_wdata = '0;
        rst = 1'b1; i_rst = 1'b1;
        repeat (3) @(negedge clk);
        rst = 1'b0; i_rst = 1'b0;

        $display("一、刚写好的指令");
        fetch(CODE, q);                                 expect_word("先取一次指                      ", OLD);
        access(1'b1, CODE, NEW, junk);
        fetch(CODE, q);                                 expect_word("用 sw 写上新指令，再取          ", OLD);
        drop_icache();
        fetch(CODE, q);                                 expect_word("作废 I-cache，再取              ", OLD);
        access(1'b0, CODE + 32'h400, '0, junk);                         // index 相同的另一行，把它挤出去
        drop_icache();
        fetch(CODE, q);                                 expect_word("D-cache 先写回，再作废 I-cache  ", NEW);

        $display("二、设备的寄存器");
        access(1'b0, FLAG, '0, q);
        mem[FLAG[11:2]] = 32'd1;                                        // 设备自己把它变成 1
        seen = 0;
        for (int i = 0; i < 100; i++) begin
            access(1'b0, FLAG, '0, q);
            seen += int'(q);
        end
        $display("  设备把状态从 0 变成 1 以后，处理器又读了 100 次，读到 1 的有 %0d 次", seen);
        if (seen != 0) $fatal(1, "和预想的不一样");
        $display("PASS  stale：两种旧副本都看到了");
        $finish(0);
    end
endmodule

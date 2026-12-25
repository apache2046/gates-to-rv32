// spi 的测试台：一头是 APB 主设备（软件）和 mbus 主设备（窗口），另一头是一片挑剔的 flash 和一个“回声”设备。
//   ① 软件读 JEDEC ID，波形就截这一段   ② 两个 FIFO：塞满、不取、慢慢取，一个字节都不许丢
//   ③ 窗口：随机地址、随机拍数、随机停顿，和 flash 的内容核对   ④ 软件和窗口抢 flash：谁也不许弄坏谁
`timescale 1ns/1ps
module tb_spi;
    logic           clk = 1'b0, rst = 1'b1;
    logic           psel, penable, pwrite, pready, pslverr, irq;
    logic [31:0]    paddr, pwdata, prdata;
    logic [3:0]     pstrb;
    mbus_pkg::req_t win_req;
    mbus_pkg::rsp_t win_rsp;
    logic           sck, mosi;
    logic [1:0]     cs_n;
    tri1            miso;                                 // 没有人驱动时，被上拉电阻拉到 1
    always #10 clk = ~clk;                                // 50 MHz

    apb_master  m (.*);
    mbus_master #(.NAME("窗口"), .SEED(9)) w (.clk, .rst, .req(win_req), .rsp(win_rsp));
    mbus_watch  #(.NAME("窗口")) watch (.clk, .rst, .req(win_req), .rsp(win_rsp));
    spi dut (.*);
    flash_model flash (.cs_n(cs_n[0]), .sck, .mosi, .miso);

    // 回声：1 号设备把上一个收到的字节原样送回来
    logic [7:0] echo = 8'h00;
    logic       echo_bit = 1'b0;
    assign miso = cs_n[1] ? 1'bz : echo_bit;
    always @(negedge cs_n[1]) echo_bit <= #6 echo[7];
    always @(posedge sck) if (!cs_n[1]) echo = {echo[6:0], mosi};
    always @(negedge sck) if (!cs_n[1]) echo_bit <= #6 echo[7];

    always @(posedge clk) if (!rst && cs_n === 2'b00) $fatal(1, "FAIL  spi：两个设备同时被选中");

    localparam logic [31:0] DATA = 32'h00, STATUS = 32'h04, CTRL = 32'h08, CS = 32'h0c, WIN = 32'h10, FLASH = 32'h2000_0000;
    logic [31:0] got;
    task automatic expect32(input logic [31:0] a, input logic [31:0] want, input string what);
        m.rd(a, got);
        if (got !== want) $fatal(1, "FAIL  spi：%0t，%s：读到 %h，应当是 %h", $realtime, what, got, want);
    endtask
    task automatic idle();                                // 等到全部换完
        do m.rd(STATUS, got); while (got[0]);
    endtask
    task automatic swap(input logic [7:0] out, output logic [7:0] in);
        m.wr(DATA, {24'd0, out});
        do m.rd(DATA, got); while (got[31]);
        in = got[7:0];
    endtask
    task automatic window(input logic [23:0] at, input int beats);
        w.read(FLASH + 32'(at), beats);
        if (w.errs != 0) $fatal(1, "FAIL  spi：%0t，窗口读 %h 报错", $realtime, at);
        for (int i = 0; i < beats; i++)
            if (w.rbuf[i] !== {flash.mem[at+4*i+3], flash.mem[at+4*i+2], flash.mem[at+4*i+1], flash.mem[at+4*i]})
                $fatal(1, "FAIL  spi：%0t，窗口读 %h：得到 %h，应当是 %h", $realtime, at + 24'(4 * i), w.rbuf[i],
                       {flash.mem[at+4*i+3], flash.mem[at+4*i+2], flash.mem[at+4*i+1], flash.mem[at+4*i]});
    endtask

    int          seed = 21, n, beats, first, again, sent;
    logic [7:0]  b, id [0:3];
    logic [23:0] at;
    initial begin
        $dumpfile("build/spi.vcd");
        $dumpvars(0, tb_spi);
        for (int i = 0; i < 65536; i++) flash.mem[i] = 8'($random(seed));
        repeat (4) @(posedge clk);
        @(negedge clk) rst = 1'b0;

        // ── ① 9f，再送三个空字节，换回来的就是 ID ──
        expect32(STATUS, 32'h0000_0002, "复位之后");
        m.wr(CTRL, 32'd0);
        m.wr(CS, 32'd1);
        m.wr(DATA, 32'h9f); m.wr(DATA, 32'h00); m.wr(DATA, 32'h00); m.wr(DATA, 32'h00);
        idle();
        for (int i = 0; i < 4; i++) begin m.rd(DATA, got); id[i] = got[7:0]; end
        m.wr(CS, 32'd0);
        $display("JEDEC ID：%h %h %h", id[1], id[2], id[3]);
        if ({id[1], id[2], id[3]} !== 24'hef4018) $fatal(1, "FAIL  spi：ID 应当是 ef 40 18");
        repeat (20) @(negedge clk);
        if (!$test$plusargs("wave")) $dumpoff;

        // ── ② FIFO：发 12 个，先一个也不取，等它自己停下来，再取 ──
        m.gap = 3;
        for (int d = 0; d < 3; d++) begin
            m.wr(CTRL, 32'(d));
            m.wr(CS, 32'd2);
            swap(8'h5a, b);
            sent = 0;
            for (int i = 0; i < 12; i++) begin
                do m.rd(STATUS, got); while (!got[1]);
                m.wr(DATA, 32'(i + 1)); sent++;
            end
            repeat (12 * 16 * (d + 1) + 50) @(negedge clk);
            expect32(STATUS, 32'h0000_0083, "收满 8 个就停下来等：还忙着，还写得进去");
            for (int i = 0; i < 12; i++) begin
                do m.rd(DATA, got); while (got[31]);
                if (got[7:0] !== (i == 0 ? 8'h5a : 8'(i))) $fatal(1, "FAIL  spi：第 %0d 个字节收到 %h，应当是 %h", i, got[7:0], i == 0 ? 8'h5a : 8'(i));
            end
            expect32(DATA, 32'h8000_0000, "取空了");
            m.wr(CS, 32'd0);
        end
        // 中断：换完才来
        m.wr(CTRL, 32'h101); if (irq !== 1'b1) $fatal(1, "FAIL  spi：空闲着，打开 IE 就该有中断");
        m.wr(CS, 32'd2); m.wr(DATA, 32'h33);
        @(negedge clk); if (irq !== 1'b0) $fatal(1, "FAIL  spi：正在换，不该有中断");
        idle(); if (irq !== 1'b1) $fatal(1, "FAIL  spi：换完了，应当有中断");
        m.rd(DATA, got); m.wr(CS, 32'd0); m.wr(CTRL, 32'd0);
        $display("两个 FIFO：塞满也不丢");

        // ── ③ 窗口：量一量，再随机 ──
        window(24'h000100, 1); first = w.t_last - w.t_req;
        window(24'h000104, 1); again = w.t_last - w.t_req;
        $display("窗口读一个字：重新开始 %0d 个周期，接着读 %0d 个周期", first, again);
        n = flash.commands;
        window(24'h000108, 2); window(24'h000110, 4); window(24'h000120, 8); window(24'h000140, 16);
        if (flash.commands != n) $fatal(1, "FAIL  spi：接着读，不该再发命令");
        w.messy = 1'b1;
        for (int d = 0; d < 4; d++) begin
            m.wr(CTRL, 32'(d));
            m.wr(WIN, d[0] ? 32'h10b : 32'h003);           // FAST READ 要空一个字节
            w.stall = 20 * d;
            at = 24'd0;
            repeat (150) begin
                beats = 1 << ($unsigned($random(seed)) % 5);
                if ($random(seed) & 1) at = 24'($unsigned($random(seed)) % 60000);
                at = at & ~24'(4 * beats - 1);
                window(at, beats);
                at = at + 24'(4 * beats);
                if ($unsigned($random(seed)) % 8 == 0) begin // ── ④ 软件插进来读一次 ID，窗口要让开，之后还能接着用 ──
                    m.wr(CS, 32'd1);
                    if ($random(seed) & 1) begin
                        w.read(FLASH, beats);
                        if (w.errs != beats) $fatal(1, "FAIL  spi：软件占着的时候读窗口，应当每一拍都报错");
                    end
                    swap(8'h9f, b); swap(8'h00, id[1]); swap(8'h00, id[2]); swap(8'h00, id[3]);
                    if ({id[1], id[2], id[3]} !== 24'hef4018) $fatal(1, "FAIL  spi：窗口用过之后，软件读到的 ID 是 %h%h%h", id[1], id[2], id[3]);
                    m.wr(CS, 32'd0);
                end
                if ($unsigned($random(seed)) % 16 == 0) begin
                    w.fill(beats, 1'b0); w.write(FLASH + 32'(at), beats);
                    if (w.errs != 1) $fatal(1, "FAIL  spi：写窗口应当报错");
                end
            end
        end
        // ── 练习 wordbuf：窗口记得上一个字 ──
        if ($test$plusargs("wordbuf")) begin
            w.messy = 1'b0; w.stall = 0;
            m.wr(CTRL, 32'd0); m.wr(WIN, 32'h003);
            window(24'h000200, 1);
            n = flash.commands;
            for (int i = 0; i < 3; i++) begin
                window(24'h000200, 1);
                if (w.t_last - w.t_req > 4 || flash.commands != n)
                    $fatal(1, "FAIL  spi：同一个字读第 %0d 遍，又去问了 flash，等了 %0d 个周期", i + 2, w.t_last - w.t_req);
            end
            window(24'h000204, 1);                         // 接着读，还是不用重发命令
            if (flash.commands != n) $fatal(1, "FAIL  spi：读过同一个字之后，下一个字不该重发命令");
            flash.mem[24'h000204] = ~flash.mem[24'h000204];       // 相当于软件把 flash 改写了
            m.wr(CS, 32'd1); swap(8'h9f, b); m.wr(CS, 32'd0);
            window(24'h000204, 1);
            $display("同一个字读几遍，只问一次 flash；软件用过 flash 之后，会重新去问");
        end
        $display("PASS  spi：窗口 %0d 次访问，寄存器 %0d 次，flash 收到 %0d 条命令", w.count, m.count, flash.commands);
        $finish;
    end
    initial begin
        #200_000_000;
        $fatal(1, "FAIL  spi：等太久了");
    end
endmodule

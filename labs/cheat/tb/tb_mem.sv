// 存储器的例子：三种读写同址的行为各对一份模型。地址只在 8 个里挑，让“同一拍写和读同一地址”经常发生
`timescale 1ns/1ps
module tb_mem;
    logic clk = 1'b0;
    always #5 clk = ~clk;

    int errors = 0, checks = 0;
    task automatic check(input string what, input logic [63:0] got, input logic [63:0] want);
        checks++;
        if (got !== want) begin
            errors++;
            if (errors <= 10) $display("FAIL  %0t ns  %s：得到 %h，应当是 %h", $time, what, got, want);
        end
    endtask

    // ── 单口 RAM 三种 ──
    logic we = 1'b0; logic [8:0] addr = 9'd0; logic [7:0] wdata = 8'd0, r_rf, r_wf, r_nc;
    ram_rf #(.DEPTH(512), .W(8)) u_rf (.clk, .we, .addr, .wdata, .rdata(r_rf));
    ram_wf #(.DEPTH(512), .W(8)) u_wf (.clk, .we, .addr, .wdata, .rdata(r_wf));
    ram_nc #(.DEPTH(512), .W(8)) u_nc (.clk, .we, .addr, .wdata, .rdata(r_nc));
    int m [512]; int w_rf, w_wf, w_nc;

    // ── 字节写使能 ──
    logic [3:0] wstrb = 4'd0; logic [7:0] wa = 8'd0, ra = 8'd0; logic [31:0] wd = 32'd0, rd;
    ram_be #(.WORDS(256)) u_be (.clk, .wstrb, .waddr(wa), .wdata(wd), .raddr(ra), .rdata(rd));
    logic [7:0] mb [1024]; logic [31:0] w_rd;

    // ── ROM 与寄存器堆 ──
    logic [7:0] rom_a = 8'd0, rom_d;
    rom u_rom (.clk, .addr(rom_a), .data(rom_d));
    logic        rwe = 1'b0;
    logic [4:0]  rwa = 5'd0, r1 = 5'd0, r2 = 5'd0;
    logic [31:0] rwd = 32'd0, d1, d2;
    regfile u_rgf (.clk, .we(rwe), .waddr(rwa), .wdata(rwd),
                   .raddr1(r1), .rdata1(d1), .raddr2(r2), .rdata2(d2));
    logic [31:0] mr [32];

    int hits = 0;
    initial begin
        // 先把会用到的位置写一遍：没写过的单元是 x，比较时会算不等
        for (int i = 0; i < 8; i++) begin
            @(negedge clk) we = 1'b1; addr = 9'(i * 37); wdata = 8'(i);
            m[i * 37] = i;
            wstrb = 4'hF; wa = 8'(i); wd = 32'(i); ra = 8'hFF;
            {mb[4*i+3], mb[4*i+2], mb[4*i+1], mb[4*i]} = 32'(i);
        end
        for (int i = 1; i < 32; i++) begin
            @(negedge clk) rwe = 1'b1; rwa = 5'(i); rwd = 32'(i * 257); mr[i] = 32'(i * 257);
        end
        mr[0] = 32'd0;
        @(negedge clk) we = 1'b0; wstrb = 4'h0; rwe = 1'b0; addr = 9'd0; ra = 8'd0;
        @(posedge clk); #1 w_nc = int'(r_nc);

        for (int t = 0; t < 4000; t++) begin
            @(negedge clk);
            we = 1'($urandom); addr = 9'($urandom_range(7) * 37); wdata = 8'($urandom);
            w_rf = m[addr];                                   // 读优先：写之前的值
            w_wf = we ? int'(wdata) : m[addr];                // 写优先：写进去的值
            if (!we) w_nc = m[addr];                          // 不变：写的时候读口不动
            if (we) begin hits++; m[addr] = int'(wdata); end

            wstrb = 4'($urandom); wa = 8'($urandom_range(7)); wd = $urandom;
            do ra = 8'($urandom_range(7)); while (ra == wa && wstrb != 4'h0);    // 说好了不会同时读写一处
            w_rd = {mb[4*ra+3], mb[4*ra+2], mb[4*ra+1], mb[4*ra]};
            for (int k = 0; k < 4; k++) if (wstrb[k]) mb[4*wa+k] = 8'(wd >> (8*k));

            rom_a = 8'($urandom);

            rwe = 1'($urandom); rwa = 5'($urandom_range(31)); rwd = $urandom;
            r1 = 5'($urandom_range(31)); r2 = 5'($urandom_range(31));
            #1;
            check("regfile 口 1", d1, mr[r1]);                // 异步读：当拍就有，而且是写之前的值
            check("regfile 口 2", d2, mr[r2]);
            if (rwe && rwa != 5'd0) mr[rwa] = rwd;
            @(posedge clk); #1;
            check("ram_rf", r_rf, w_rf);
            check("ram_wf", r_wf, w_wf);
            check("ram_nc", r_nc, w_nc);
            check("ram_be", rd, w_rd);
            check("rom", rom_d, (int'(rom_a) * int'(rom_a)) % 256);
        end
        check("写的次数够多", hits > 1000, 1);

        if (errors != 0) begin $display("FAIL  tb_mem：%0d 处不符", errors); $fatal(1); end
        $display("PASS  tb_mem：6 个存储器的例子，4000 拍，核对 %0d 次", checks);
        $finish;
    end
endmodule

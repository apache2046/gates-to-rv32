// 同一个接口的两种 RAM 并排跑：一边是换成 SRAM 宏的 rtl/ram.sv、rtl/mem_1rw.sv，一边是最普通的数组。随便读写，每个周期都要一样。
// 处理器和电脑里用到的几种大小各来一个。
`timescale 1ns / 1ps
// 一个写口、一个读口。同时读写同一个地址时读出来的东西作废，这一拍不比
module one #(parameter int DEPTH = 512, WIDTH = 32, LANE = WIDTH) (input logic clk, output int errors, output int reads);
    localparam int AW = $clog2(DEPTH);
    logic [AW-1:0]         raddr, waddr;
    logic [WIDTH-1:0]      wdata, rdata, want, model [DEPTH];
    logic [WIDTH/LANE-1:0] we;
    logic                  known [DEPTH], check;
    ram #(.DEPTH(DEPTH), .WIDTH(WIDTH), .LANE(LANE)) dut (.*);

    initial begin
        errors = 0; reads = 0; check = 0; we = '0; raddr = '0; waddr = '0; wdata = '0;
        for (int i = 0; i < DEPTH; i++) known[i] = 0;
    end
    always @(posedge clk) begin
        if (check) begin
            reads++;
            if (rdata !== want) begin
                if (errors < 3) $display("  错：%0d × %0d 读出 %h，应当是 %h（%0t）", DEPTH, WIDTH, rdata, want, $time);
                errors++;
            end
        end
        check <= known[raddr] && !(we != 0 && waddr == raddr);
        want  <= model[raddr];
        for (int i = 0; i < WIDTH / LANE; i++) if (we[i]) model[waddr][LANE*i +: LANE] <= wdata[LANE*i +: LANE];
        if (&we) known[waddr] <= 1;             // 整个字写过一遍，里面的内容才算有数
        // 地址挑得很集中，常常读到刚写过的地方；偶尔跳远一点，把高位地址线也用上
        raddr <= #1 AW'($urandom_range(0, 7)) ^ (($urandom_range(0, 3) == 0) ? AW'($urandom) : '0);
        waddr <= #1 AW'($urandom_range(0, 7)) ^ (($urandom_range(0, 3) == 0) ? AW'($urandom) : '0);
        we    <= #1 ($urandom_range(0, 1) == 0) ? '1 : (WIDTH/LANE)'($urandom);
        wdata <= #1 WIDTH'({$urandom, $urandom, $urandom});
    end
endmodule

// 单口：读、写、歇着，轮着来。不读的时候，读出口要保持
module one_rw #(parameter int DEPTH = 1024) (input logic clk, output int errors, output int reads);
    localparam int AW = $clog2(DEPTH);
    logic          en, known [DEPTH], check;
    logic [3:0]    we;
    logic [AW-1:0] addr;
    logic [31:0]   wdata, rdata, want, model [DEPTH];
    mem_1rw #(.DEPTH(DEPTH)) dut (.*);

    initial begin
        errors = 0; reads = 0; check = 0; en = 0; we = '0; addr = '0; wdata = '0;
        for (int i = 0; i < DEPTH; i++) known[i] = 0;
    end
    always @(posedge clk) begin
        if (check) begin
            reads++;
            if (rdata !== want) begin
                if (errors < 3) $display("  错：单口 %0d × 32 读出 %h，应当是 %h（%0t）", DEPTH, rdata, want, $time);
                errors++;
            end
        end
        if (en && we == 0) begin
            check <= known[addr];
            want  <= model[addr];
        end
        for (int i = 0; i < 4; i++) if (en && we[i]) model[addr][8*i +: 8] <= wdata[8*i +: 8];
        if (en && &we) known[addr] <= 1;
        en    <= #1 $urandom_range(0, 3) != 0;
        we    <= #1 ($urandom_range(0, 1) == 0) ? 4'd0 : ($urandom_range(0, 1) == 0) ? 4'hf : 4'($urandom);
        addr  <= #1 AW'($urandom_range(0, 7)) ^ (($urandom_range(0, 3) == 0) ? AW'($urandom) : '0);
        wdata <= #1 $urandom;
    end
endmodule

module tb;
    localparam int N = 12;
    logic clk = 0;
    always #5 clk = !clk;
    int e [N], r [N];
    one #(.DEPTH(512),  .WIDTH(32), .LANE(8))  u0  (.clk, .errors(e[0]),  .reads(r[0]));      // D-cache 的数据
    one #(.DEPTH(512),  .WIDTH(32))            u1  (.clk, .errors(e[1]),  .reads(r[1]));      // I-cache 的数据
    one #(.DEPTH(128),  .WIDTH(23))            u2  (.clk, .errors(e[2]),  .reads(r[2]));      // tag，每行 16 字节时
    one #(.DEPTH(64),   .WIDTH(22))            u3  (.clk, .errors(e[3]),  .reads(r[3]));      // tag，每行 32 字节时
    one #(.DEPTH(64),   .WIDTH(23))            u4  (.clk, .errors(e[4]),  .reads(r[4]));
    one #(.DEPTH(256),  .WIDTH(57))            u5  (.clk, .errors(e[5]),  .reads(r[5]));      // BTB
    one #(.DEPTH(64),   .WIDTH(59))            u6  (.clk, .errors(e[6]),  .reads(r[6]));
    one #(.DEPTH(1024), .WIDTH(2))             u7  (.clk, .errors(e[7]),  .reads(r[7]));      // PHT
    one #(.DEPTH(256),  .WIDTH(2))             u8  (.clk, .errors(e[8]),  .reads(r[8]));
    one #(.DEPTH(1024), .WIDTH(32), .LANE(16)) u9  (.clk, .errors(e[9]),  .reads(r[9]));      // 终端的字符内存
    one #(.DEPTH(64),   .WIDTH(32), .LANE(8))  u10 (.clk, .errors(e[10]), .reads(r[10]));     // 又浅又要按字节写
    one_rw #(.DEPTH(1024))                     u11 (.clk, .errors(e[11]), .reads(r[11]));     // 片上 RAM
    int errors = 0, reads = 0;
    initial begin
        repeat (20000) @(posedge clk);
        for (int i = 0; i < N; i++) begin
            errors += e[i];
            reads  += r[i];
            if (r[i] < 5000) errors++;                                                       // 没怎么比过，也算错
        end
        if (errors == 0) $display("PASS  ram：%0d 种大小，比了 %0d 次读出，全都一样", N, reads);
        else             $display("FAIL  ram：比了 %0d 次，%0d 次不一样", reads, errors);
        $finish;
    end
endmodule

`timescale 1ns / 1ps
// IHP 单口宏的样子，只留下这道题要用的几个口。不读的时候 dout 保持原来的值
module macro_512x32 (
    input  logic        clk, men, wen,
    input  logic [8:0]  addr,
    input  logic [31:0] din, bm,        // bm：按位写，是 1 的位才写进去
    output logic [31:0] dout
);
    logic [31:0] mem [512];
    always_ff @(posedge clk)
        if (men) begin
            if (wen) mem[addr] <= (mem[addr] & ~bm) | (din & bm);
            else     dout <= mem[addr];
        end
endmodule

// 旁边放一个普通的数组，两边做同样的事。输入在下降沿改；rdata 每个周期看两次：
// 输入刚改过、时钟还没有来的时候它不许动，上升沿以后它才可以换成新读到的数
module tb_bank;
    logic        clk = 0, en = 0;
    logic [3:0]  we = 0;
    logic [10:0] addr = 0;
    logic [31:0] wdata = 0, rdata;
    logic [31:0] model [2048], want;
    bit          known = 0;
    int          errors = 0, reads = 0, holds = 0;

    always #5 clk = !clk;
    bank dut (.*);

    task compare(input string when);
        if (known && rdata !== want) begin
            if (errors < 4)
                $display("  不对  %0t：%s，地址 %0d（第 %0d 块），rdata 是 %h，应当是 %h", $time, when, addr, addr[10:9], rdata, want);
            errors++;
        end
    endtask

    task step(input logic e, input logic [3:0] w, input logic [10:0] a, input logic [31:0] d);
        @(negedge clk);
        en = e; we = w; addr = a; wdata = d;
        #1 compare("输入刚换，时钟沿还没有到");
        @(posedge clk);
        if (e && w == 0) begin
            want  = model[a];
            known = 1;
            reads++;
        end else holds++;
        for (int i = 0; i < 4; i++) if (e && w[i]) model[a][8*i +: 8] = d[8*i +: 8];
        #1 compare(!e ? "空闲，应当保持" : w == 0 ? "读" : "写，应当保持");
    endtask

    initial begin
        for (int i = 0; i < 2048; i++) step(1, 4'hf, 11'(i), 32'(i) * 32'h9e3779b1);
        for (int i = 0; i < 2048; i++) step(1, 4'h0, 11'(i), 0);
        for (int i = 0; i < 6000; i++)
            step($urandom_range(0, 3) != 0, ($urandom_range(0, 1) == 0) ? 4'd0 : 4'($urandom), {2'($urandom), 9'($urandom_range(0, 7))}, $urandom);
        if (errors == 0) $display("PASS  bank：读了 %0d 次，保持了 %0d 次，都和普通的数组一样", reads, holds);
        else             $display("FAIL  bank：%0d 处不对", errors);
        $finish;
    end
endmodule

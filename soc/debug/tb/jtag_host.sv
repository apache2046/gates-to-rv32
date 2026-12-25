// 测试台用：扮演调试器那一头，扳动 tck、tms、tdi。tck 不和任何时钟对齐：每个电平多长都是随机的，中间还会随机停一停。
//   lo、hi      每个电平最短、最长多少 ps
//   pause       每走一个 tck，有百分之几的机会停住一会儿（最多 2 µs）
// tms、tdi 在 tck 变低之后才换新值；tdo 在 tck 变高的那一刻看，和真的调试器一样。
`timescale 1ns/1ps
module jtag_host (
    output logic tck,
    output logic tms,
    output logic tdi,
    input  logic tdo
);
    int lo = 20000, hi = 20000, pause = 0, seed = 1;
    logic [3:0] where = 4'd0;                   // 只给波形看的：现在在扫描哪个寄存器（4'h1 = IR，4'hd = DR）

    function automatic int between(input int a, input int b);
        between = a + int'($unsigned($random(seed)) % (b - a + 1));
    endfunction

    initial {tck, tms, tdi} = 3'b000;

    // 走一个 tck：放好 tms、tdi，拉高，看 tdo，再拉低
    logic seen;
    task automatic step(input logic m, input logic d);
        tms = m;
        tdi = d;
        #(between(lo, hi) * 1ps);
        if (between(1, 100) <= pause) #(between(1000, 2000000) * 1ps);
        seen = tdo;
        tck  = 1'b1;
        #(between(lo, hi) * 1ps);
        tck  = 1'b0;
        #1ps;
    endtask

    task automatic reset();                     // 不管现在在哪里，5 个 1 一定回到 Test-Logic-Reset
        repeat (5) step(1'b1, 1'b0);
        step(1'b0, 1'b0);                       // 停在 Run-Test/Idle
    endtask

    // 从 Run-Test/Idle 出发，扫描一趟，再回到 Run-Test/Idle
    logic [63:0] got;
    task automatic scan(input logic is_ir, input int n, input logic [63:0] send);
        where = is_ir ? 4'h1 : 4'hd;
        step(1'b1, 1'b0);
        if (is_ir) step(1'b1, 1'b0);
        step(1'b0, 1'b0);                       // → Capture
        step(1'b0, 1'b0);                       // → Shift
        got = 64'd0;
        for (int i = 0; i < n; i++) begin
            step(i == n - 1, send[i]);
            got[i] = seen;
        end
        step(1'b1, 1'b0);                       // → Update
        step(1'b0, 1'b0);                       // → Run-Test/Idle：Update 这时才生效
        where = 4'd0;
    endtask
    task automatic ir(input logic [4:0] v);
        scan(1'b1, 5, 64'(v));
    endtask
    task automatic idle(input int n);
        repeat (n) step(1'b0, 1'b0);
    endtask

    // 一趟 dmi 扫描（ir 已经是 11）。送出 op、addr、data，收到的是上一次的结果
    logic [1:0]  stat;
    logic [31:0] data;
    task automatic dmi(input logic [1:0] op, input logic [6:0] addr, input logic [31:0] value);
        scan(1'b0, 41, {23'd0, addr, value, op});
        {data, stat} = got[33:0];
    endtask
endmodule

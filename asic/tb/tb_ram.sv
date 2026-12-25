// 存储器的测试台：随机读写，每次读出的数据和一份模型比。宏 RAM 选择测哪一个（ram_ff 或 ram_latch）。
`ifndef RAM
`define RAM ram_ff
`endif
module tb_ram;
    timeunit 1ns; timeprecision 1ps;
    localparam int WORDS = 48;                          // 故意不是 2 的幂
    localparam int WIDTH = 13;

    logic             clk = 1'b0, en = 1'b0, we = 1'b0;
    logic [5:0]       addr = '0;
    logic [WIDTH-1:0] wdata = '0, rdata;
    logic [WIDTH-1:0] model [WORDS];
    logic [WIDTH-1:0] expected;
    logic             check = 1'b0;
    int               errors = 0, reads = 0, fresh = 0;

    `RAM #(.WORDS (WORDS), .WIDTH (WIDTH)) dut (.*);

    always #5 clk = ~clk;

    // 一次访问；读的结果在下一个上升沿之后比较。没有访问的拍子 rdata 应当保持不变。
    // clk 还为高时先给一组错的输入（要写另一个字），专门考时钟门控：真的 ICG 不受影响
    task automatic access(input logic e, input logic w, input logic [5:0] a, input logic [WIDTH-1:0] d);
        en = 1'b1; we = 1'b1; addr = 6'($urandom_range(WORDS - 1)); wdata = WIDTH'($urandom);
        #1 en = e; we = w; addr = a; wdata = d;
        @(posedge clk);
        #3;
        if (check) begin
            reads++;
            if (rdata !== (e && !w ? model[a] : expected)) begin
                errors++;
                if (errors <= 3) $display("%0t：addr %0d 读出 %h，应为 %h", $time, a, rdata, e && !w ? model[a] : expected);
            end
        end
        if (e && !w) begin expected = model[a]; check = 1'b1; end
        if (e &&  w) model[a] = d;
    endtask

    initial begin
        logic [5:0] last;
        $timeformat(-9, 0, " ns", 0);
        last = '0;
        for (int i = 0; i < WORDS; i++) access(1'b1, 1'b1, 6'(i), WIDTH'($urandom));
        for (int n = 0; n < 20000; n++) begin
            logic [5:0] a;
            a = ($urandom_range(3) == 0) ? last : 6'($urandom_range(WORDS - 1));
            if (en && we && a == addr) fresh++;
            last = a;
            access($urandom_range(7) != 0, 1'($urandom), a, WIDTH'($urandom));
        end
        if (errors == 0 && reads > 19000 && fresh > 1000) $display("PASS  核对了 %0d 拍的输出，全部正确；%0d 次访问的是上一拍刚写的那个字", reads, fresh);
        else begin
            $display("FAIL  核对了 %0d 拍的输出，%0d 拍不对", reads, errors);
            $fatal(1);
        end
        $finish(0);
    end
endmodule

// valid3 的测试台：像素断断续续地来，每个有效的像素应当恰好隔 3 个上升沿出来，并带着自己的 last。
// 中途还会复位一次：已经在路上的像素作废，复位之后不许再冒出来
`timescale 1ns/1ps
module tb_valid3;
    logic       clk = 1'b0, rst = 1'b1;
    logic       in_valid = 1'b0, in_last = 1'b0;
    logic [7:0] r = '0, g = '0, b = '0;
    logic       out_valid, out_last;
    logic [7:0] y;

    valid3 dut (.clk(clk), .rst(rst), .in_valid(in_valid), .in_last(in_last), .r(r), .g(g), .b(b),
                .out_valid(out_valid), .out_last(out_last), .y(y));

    always #5 clk = ~clk;

    // 参考：三级的影子，每一级记着“有没有像素、灰度几、是不是最后一个”
    logic [2:0] v = '0, l = '0;
    logic [7:0] m [3];
    int         got = 0;

    task automatic fail(input string why);
        $display("FAIL  valid3：%0t ns，%s", $time, why);
        $fatal(1);
    endtask

    function automatic logic [7:0] gray(input logic [7:0] fr, input logic [7:0] fg, input logic [7:0] fb);
        gray = 8'((32'(fr) * 77 + 32'(fg) * 150 + 32'(fb) * 29 + 128) / 256);
    endfunction

    always @(posedge clk) begin
        m[2] = m[1]; m[1] = m[0]; m[0] = gray(r, g, b);
        l    = {l[1:0], in_last};
        v    = rst ? 3'b000 : {v[1:0], in_valid};
        #1;
        if (out_valid === 1'bx)       fail("out_valid 是不确定的值：记录 valid 的寄存器复位了吗？");
        if (out_valid && !v[2]) begin
            if (rst || v == 3'b000)   fail("out_valid = 1，但这时一个有效的像素也没有：是不是没有复位，或者走得太快？");
            else                      fail("out_valid = 1，但第 3 级里没有像素：标志比数据早到了");
        end
        if (!out_valid && v[2])       fail("第 3 级里有像素，out_valid 却是 0：标志来晚了，或者丢了");
        if (out_valid && y !== m[2])  fail($sformatf("y = %0d，应当是 %0d", y, m[2]));
        if (out_valid && out_last !== l[2]) fail($sformatf("这个像素的 out_last = %b，应当是 %b", out_last, l[2]));
        if (out_valid) got++;
    end

    initial begin
        $timeformat(-9, 0, "", 0);
        $dumpfile("build/valid3.vcd");
        $dumpvars(0, tb_valid3);
        repeat (2) @(negedge clk);
        rst = 1'b0;
        for (int i = 0; i < 2000; i++) begin
            in_valid = ($urandom % 3) != 0;
            in_last  = ($urandom % 4) == 0;
            r = 8'($urandom); g = 8'($urandom); b = 8'($urandom);
            rst = (i % 250 == 249);                    // 每 250 个周期复位一次，这时路上多半还有像素
            @(negedge clk);
            if (i == 20) $dumpoff;
        end
        $display("PASS  valid3：%0d 个像素带着自己的标志出来，中途复位 8 次，没有多一个", got);
        $finish;
    end
endmodule

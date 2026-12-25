// 三种摆法并排跑：同样的输入，每个周期的输出都要一样，而且等于三个沿之前的输入算出来的 fold(min(a, b) + c)
`timescale 1ns/1ps
module tb_borrow;
    logic        clk = 1'b0;
    logic [31:0] a, b, c, y_ff, y_rt, y_latch;

    pipe_ff    u_ff    (.clk, .a, .b, .c, .y (y_ff));
    pipe_rt    u_rt    (.clk, .a, .b, .c, .y (y_rt));
    pipe_latch u_latch (.clk, .a, .b, .c, .y (y_latch));
    always #5 clk = ~clk;

    function automatic logic [31:0] model(input logic [31:0] p, q, r);
        logic [31:0] s;
        s     = ((p < q) ? p : q) + r;
        model = s ^ {s[15:0], s[31:16]};
    endfunction

    logic [31:0] want [3];                                // 进来的数，第三个沿之后才出来
    int          bad = 0, seen = 0;

    initial begin
        for (int i = 0; i < 2000; i++) begin
            @(negedge clk);
            a = $urandom;
            b = (i % 5 == 0) ? a + 32'd1 : $urandom;      // 时不时让两个数只差 1，比较要一直看到最低位
            c = (i % 7 == 0) ? 32'hFFFF_FFFF : $urandom;  // 时不时来一个进位能传到头的数
            @(posedge clk);
            #1;
            want[2] = want[1];
            want[1] = want[0];
            want[0] = model(a, b, c);
            if (i >= 2) begin
                seen++;
                if (y_ff !== want[2] || y_rt !== want[2] || y_latch !== want[2]) begin
                    bad++;
                    if (bad <= 3) $display("第 %0d 个周期：应当是 %h，ff = %h，rt = %h，latch = %h", i, want[2], y_ff, y_rt, y_latch);
                end
            end
        end
        if (bad != 0) $fatal(1, "FAIL  borrow：%0d 个周期不一样", bad);
        $display("PASS  borrow：%0d 个周期，三种摆法的输出全都一样", seen);
        $finish;
    end
endmodule

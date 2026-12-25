// 八个单元排成一列，进位从下往上走。先当加法器用，再关掉进位，检查它还能当普通单元用。
module tb_carrycell;
    logic        clk = 1'b0, run = 1'b0;
    logic [37:0] cfg [8];
    logic [31:0] net;
    logic [7:0]  a = 8'd0, b = 8'd0, out, plain;
    logic [8:0]  c;
    logic [15:0] table_q;
    int          bad = 0;
    assign c[0] = 1'b0;
    assign net  = {16'd0, b, a};                // 0 – 7 是 a，8 – 15 是 b，其余是 0

    for (genvar i = 0; i < 8; i++) begin : g
        carrycell u_dut (.clk, .run, .cfg(cfg[i]), .net, .cin(c[i]), .out(out[i]), .cout(c[i+1]));
        mini_cell u_ref (.clk, .run, .cfg(cfg[i][36:0]), .net, .out(plain[i]));
    end
    always #5 clk = ~clk;

    initial begin
        // 加法器：真值表 = 输入 0 ^ 输入 1 ^ 输入 3，输入 3 换成进位，输入 2 不用
        for (int k = 0; k < 16; k++) table_q[k] = k[0] ^ k[1] ^ k[3];
        for (int i = 0; i < 8; i++) cfg[i] = {1'b1, 5'd31, 5'd31, 5'(8 + i), 5'(i), 1'b0, table_q};
        run = 1'b1;
        for (int i = 0; i < 1000 && bad == 0; i++) begin
            {a, b} = 16'($urandom);
            #1;
            if ({c[8], out} !== 9'(a) + 9'(b)) begin
                bad++;
                $display("FAIL  加法器：%0d + %0d 应当是 %0d，得到 %0d", a, b, 9'(a) + 9'(b), {c[8], out});
            end
        end
        // 关掉进位链：随便写的配置，和原来的单元一样
        for (int n = 0; n < 200 && bad == 0; n++) begin
            @(negedge clk);
            run = 1'b0;
            for (int i = 0; i < 8; i++) cfg[i] = {1'b0, 5'($urandom), 32'($urandom)};
            @(negedge clk);
            run = 1'b1;
            repeat (5) begin
                {a, b} = 16'($urandom);
                @(negedge clk);
                if (out !== plain) begin
                    bad++;
                    $display("FAIL  cfg[37] = 0 的时候，应当和原来的单元完全一样");
                    break;
                end
            end
        end
        if (bad == 0) $display("PASS  八个单元做成一个 8 位加法器；关掉进位链，它还是原来的单元");
        $finish;
    end
endmodule

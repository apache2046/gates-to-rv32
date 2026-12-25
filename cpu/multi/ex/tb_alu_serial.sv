// 检查串行 ALU：十种运算，每种先试几组容易出错的数，再试随机数，和组合逻辑的 alu.sv 比。
`timescale 1ns/1ps
module tb_alu_serial;
    logic             clk = 1'b0, rst = 1'b1, valid = 1'b0, ready;
    logic [31:0]      a = 32'd0, b = 32'd0, y, want;
    alu_pkg::alu_op_t op = alu_pkg::ALU_ADD;
    alu_serial dut  (.*);
    alu        good (.a, .b, .op, .y (want));
    always #5 clk = ~clk;

    int fails = 0, wrong, cycles, slow = 0;

    // 给一组数，等到 ready，核对结果
    task one(input logic [31:0] x, input logic [31:0] z);
        a = x;
        b = z;
        valid = 1'b1;
        cycles = 1;
        #1;
        while (!ready && cycles < 100) begin
            @(negedge clk);
            cycles++;
        end
        if (cycles > slow) slow = cycles;
        if (!ready) $fatal(1, "等了 100 个周期，ready 一直没有来");
        if (y !== want) begin
            if (wrong == 0) $display("FAIL  %-9s a = %h，b = %h：得到 %h，应当是 %h", op.name(), a, b, y, want);
            wrong++;
        end
        @(negedge clk);
        // 有时候接着就来下一个，有时候歇几个周期
        if ($urandom_range(1) == 1) begin
            valid = 1'b0;
            repeat ($urandom_range(3)) @(negedge clk);
        end
    endtask

    logic [31:0] edge_case [6] = '{32'd0, 32'd1, 32'hFFFF_FFFF, 32'h8000_0000, 32'h7FFF_FFFF, 32'd31};
    initial begin
        repeat (3) @(negedge clk);
        rst = 1'b0;
        op = op.first();
        for (int k = 0; k < op.num(); k++) begin
            wrong = 0;
            for (int i = 0; i < 6; i++) for (int j = 0; j < 6; j++) one(edge_case[i], edge_case[j]);
            for (int i = 0; i < 100; i++) one($urandom, $urandom);
            if (wrong == 0) $display("对    %s", op.name());
            else            fails++;
            op = op.next();
        end
        if (fails != 0) $fatal(1, "十种运算里有 %0d 种不对", fails);
        $display("PASS  alu_serial：十种运算都对，一次最多 %0d 个周期", slow);
        $finish(0);
    end
endmodule

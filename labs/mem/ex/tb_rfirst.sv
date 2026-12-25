// 只用 4 个单元，让读写经常撞在一起，还经常连着几个周期撞
`timescale 1ns/1ps
module tb_rfirst;
    logic       clk = 1'b0;
    logic       rst, we;
    logic [3:0] waddr, raddr;
    logic [7:0] wdata, rdata, want;
    logic [7:0] model [16];
    int         errors = 0, same = 0, next = 0;
    logic       prev_we = 1'b0;
    logic [3:0] prev_a = '0;
    string      hint;

    rfirst #(.WIDTH(8), .DEPTH(16)) dut (.*);

    always #5 clk = ~clk;

    initial begin
        $dumpfile("build/rfirst.vcd");
        $dumpvars(0, tb_rfirst);
        rst = 1'b1; we = 1'b0; waddr = '0; wdata = '0; raddr = '0;
        repeat (2) @(posedge clk);
        @(negedge clk) rst = 1'b0;
        for (int i = 0; i < 4000; i++) begin
            we = (i < 16) ? 1'b1 : 1'($urandom);
            waddr = (i < 16) ? 4'(i) : {2'b00, 2'($urandom)};
            wdata = (i < 16) ? 8'h10 + 8'(i) : 8'($urandom);
            raddr = {2'b00, 2'($urandom)};
            if (i >= 16 && i < 19) begin              // 固定的开头：写单元 3 的同时读它，接着再读两次
                we = (i == 16); waddr = 4'd3; wdata = 8'h77; raddr = 4'd3;
            end
            want = model[raddr];
            if (we && waddr == raddr) same++;
            if (prev_we && prev_a == raddr) next++;
            @(posedge clk);
            #1;
            if (rdata !== want) begin
                errors++;
                hint = "";
                if (we && waddr == raddr)              hint = "（这个沿正在写它，要的是旧值）";
                else if (prev_we && prev_a == raddr)   hint = "（上一个沿刚写过它，要的是新值）";
                if (errors <= 3) $display("FAIL  %0t ps：读单元 %0d 得到 %h，应当是 %h%s", $time, raddr, rdata, want, hint);
            end
            if (we) model[waddr] = wdata;
            prev_we = we; prev_a = waddr;
            @(negedge clk);
        end
        if (errors != 0) $fatal(1, "rfirst：共 %0d 次读出不对", errors);
        $display("PASS  rfirst：4000 个周期，同一个沿撞上 %0d 次，写完紧接着读 %0d 次", same, next);
        $finish;
    end
endmodule

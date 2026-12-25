// 两个口同时随机读写。两个口写同一个单元没有定义，激励里避开；一写一读撞上时应当读出 x
`timescale 1ns/1ps
module tb_ram_tdp;
    logic       clk = 1'b0;
    logic       we_a, we_b;
    logic [3:0] addr_a, addr_b;
    logic [7:0] wdata_a, wdata_b, rdata_a, rdata_b;
    logic [7:0] model [16];
    logic [7:0] want_a = 8'hxx, want_b = 8'hxx;
    int         errors = 0;

    ram_tdp #(.WIDTH(8), .DEPTH(16)) dut (.*);

    always #5 clk = ~clk;

    initial begin
        $dumpfile("build/ram_tdp.vcd");
        $dumpvars(0, tb_ram_tdp);
        we_a = 1'b0; we_b = 1'b0; addr_a = '0; addr_b = '0; wdata_a = '0; wdata_b = '0;
        repeat (3000) begin
            @(negedge clk);
            we_a = 1'($urandom); addr_a = 4'($urandom); wdata_a = 8'($urandom);
            we_b = 1'($urandom); addr_b = 4'($urandom); wdata_b = 8'($urandom);
            if (we_a && we_b && addr_a == addr_b) we_b = 1'b0;
            if (!we_a) want_a = (we_b && addr_a == addr_b) ? 8'hxx : model[addr_a];
            if (!we_b) want_b = (we_a && addr_a == addr_b) ? 8'hxx : model[addr_b];
            @(posedge clk);
            if (we_a) model[addr_a] = wdata_a;
            if (we_b) model[addr_b] = wdata_b;
            #1;
            if (rdata_a !== want_a || rdata_b !== want_b) begin
                errors++;
                if (errors <= 3) $display("FAIL  %0t ps：A 口 %h（应当 %h），B 口 %h（应当 %h）", $time, rdata_a, want_a, rdata_b, want_b);
            end
        end
        if (errors != 0) $fatal(1, "ram_tdp：共 %0d 个周期不对", errors);
        $display("PASS  ram_tdp：两个口各 3000 个周期");
        $finish;
    end
endmodule

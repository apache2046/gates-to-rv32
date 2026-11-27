`timescale 1ns/1ps
module tb_ram_be;
    logic        clk = 1'b0;
    logic [3:0]  wstrb, addr;
    logic [31:0] wdata, rdata;
    logic [31:0] model [16];
    int          errors = 0;

    ram_be #(.DEPTH(16)) dut (.*);

    always #5 clk = ~clk;

    initial begin
        // 先整字写满，再随机地按字节写
        for (int i = 0; i < 16; i++) begin
            @(negedge clk) wstrb = 4'b1111; addr = i[3:0]; wdata = 32'h1111_1111 * i;
            model[i] = wdata;
        end
        repeat (2000) begin
            @(negedge clk);
            wstrb = 4'($urandom); addr = 4'($urandom); wdata = $urandom;
            #1;
            if (rdata !== model[addr]) begin
                if (errors < 4) $display("FAIL  addr=%0d  rdata=%h，期望 %h", addr, rdata, model[addr]);
                errors++;
            end
            for (int b = 0; b < 4; b++) if (wstrb[b]) model[addr][8*b +: 8] = wdata[8*b +: 8];
        end
        if (errors != 0) $fatal(1, "ram_be：%0d 次读出不对", errors);
        $display("PASS  ram_be");
        $finish;
    end
endmodule

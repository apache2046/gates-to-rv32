// 三个单口 RAM 接同一组输入，只有“写的那个周期读出端给什么”不同
`timescale 1ns/1ps
module tb_bram;
    logic       clk = 1'b0;
    logic       we;
    logic [3:0] addr;
    logic [7:0] wdata, q_wf, q_rf, q_nc;
    logic [7:0] model [16];
    logic [7:0] last = 8'hxx;        // 上一次读到的值，“不变”那一种要用
    int         errors = 0;

    bram_wf #(.WIDTH(8), .DEPTH(16)) u_wf (.clk, .we, .addr, .wdata, .rdata(q_wf));
    bram_rf #(.WIDTH(8), .DEPTH(16)) u_rf (.clk, .we, .addr, .wdata, .rdata(q_rf));
    bram_nc #(.WIDTH(8), .DEPTH(16)) u_nc (.clk, .we, .addr, .wdata, .rdata(q_nc));

    always #5 clk = ~clk;

    task automatic same(input string who, input logic [7:0] got, input logic [7:0] want);
        if (got !== want) begin
            errors++;
            if (errors <= 3) $display("FAIL  %0t ps，%s：得到 %h，应当是 %h", $time, who, got, want);
        end
    endtask

    task automatic cyc(input logic w, input logic [3:0] a, input logic [7:0] d);
        logic [7:0] old;
        @(negedge clk);
        we = w; addr = a; wdata = d;
        @(posedge clk);
        old = model[a];
        if (w) model[a] = d;
        else   last = old;
        #1;
        same("写优先", q_wf, w ? d : old);
        same("读优先", q_rf, old);
        same("不变",   q_nc, last);
    endtask

    initial begin
        $dumpfile("build/bram.vcd");
        $dumpvars(0, tb_bram);
        we = 1'b0; addr = '0; wdata = '0;
        cyc(1, 4'd5, 8'h11);
        cyc(1, 4'd6, 8'h22);
        cyc(0, 4'd6, 8'h00);         // 读 6：三个都给 22
        cyc(1, 4'd5, 8'h33);         // 写 5：读出端各给各的
        cyc(0, 4'd5, 8'h00);         // 再读 5：三个又一样了
        cyc(0, 4'd6, 8'h00);
        repeat (2000) cyc(1'($urandom), 4'($urandom), 8'($urandom));
        if (errors != 0) $fatal(1, "bram：共 %0d 处不对", errors);
        $display("PASS  bram：三种行为都和模型一致，2006 个周期");
        $finish;
    end
endmodule

// 两种移位寄存器接同一组输入，输出必须一直相同。一对 N = 6（看波形），一对 N = 100（不是 2 的幂）
`timescale 1ns/1ps
module tb_shift;
    logic       clk = 1'b0;
    logic       rst, en;
    logic [7:0] din, ff6, ram6, ff100, ram100;
    int         moved = 0, errors = 0;

    shift_ff  #(.N(6))   u_ff6    (.clk, .en, .din, .dout(ff6));
    shift_ram #(.N(6))   u_ram6   (.clk, .rst, .en, .din, .dout(ram6));
    shift_ff  #(.N(100)) u_ff100  (.clk, .en, .din, .dout(ff100));
    shift_ram #(.N(100)) u_ram100 (.clk, .rst, .en, .din, .dout(ram100));

    // 仿真器默认不把数组记进波形，所以给要看的 5 个单元各接一根线出来
    logic [7:0] cell0, cell1, cell2, cell3, cell4;
    assign cell0 = u_ram6.mem[0];
    assign cell1 = u_ram6.mem[1];
    assign cell2 = u_ram6.mem[2];
    assign cell3 = u_ram6.mem[3];
    assign cell4 = u_ram6.mem[4];

    always #5 clk = ~clk;

    initial begin
        $dumpfile("build/shift.vcd");
        $dumpvars(0, tb_shift);
        rst = 1'b1; en = 1'b0; din = 8'h00;
        @(negedge clk) rst = 1'b0;
        for (int i = 0; i < 3000; i++) begin
            en  = (i < 16) ? 1'b1 : 1'($urandom);
            din = 8'(i + 1);
            @(posedge clk);
            if (en) moved++;
            #1;
            if (moved >= 6   && ff6   !== ram6)   begin errors++; if (errors <= 3) $display("FAIL  %0t ps，N=6：%h 对 %h", $time, ram6, ff6); end
            if (moved >= 100 && ff100 !== ram100) begin errors++; if (errors <= 3) $display("FAIL  %0t ps，N=100：%h 对 %h", $time, ram100, ff100); end
            @(negedge clk);
        end
        if (errors != 0) $fatal(1, "shift：共 %0d 处不同", errors);
        $display("PASS  shift：挪了 %0d 次，触发器版和 RAM 版的输出处处相同", moved);
        $finish;
    end
endmodule

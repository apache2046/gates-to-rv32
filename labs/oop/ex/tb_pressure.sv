// 练习 pressure 的顶层：和 tb_class.sv 一样，只是固定跑 my_test、300 笔，并报告命中了几个仓。
`timescale 1ns/1ps
module tb_pressure;
    import fifo_pkg::*;
    import pressure_pkg::*;

    logic clk = 1'b0;
    always #5 clk = ~clk;
    fifo_if bus (.clk(clk));

    fifo #(.WIDTH(8), .DEPTH(16)) dut (
        .clk      (clk),           .rst       (bus.rst),
        .in_valid (bus.in_valid),  .in_ready  (bus.in_ready),  .in_data  (bus.in_data),
        .out_valid(bus.out_valid), .out_ready (bus.out_ready), .out_data (bus.out_data)
    );

    my_test t;

    // 仓的总数固定是 40，由各覆盖点的百分比换算成命中个数
    function automatic int hits(coverage c);
        return int'(c.cg.cp_level.get_inst_coverage() * 0.04) + int'(c.cg.cp_in.get_inst_coverage() * 0.03)
             + int'(c.cg.cp_out.get_inst_coverage() * 0.03) + int'(c.cg.level_in.get_inst_coverage() * 0.08)
             + int'(c.cg.level_out.get_inst_coverage() * 0.07) + int'(c.cg.in_out.get_inst_coverage() * 0.08)
             + int'(c.cg_data.cp_data.get_inst_coverage() * 0.03) + int'(c.cg_stall.cp_stall.get_inst_coverage() * 0.04);
    endfunction

    initial begin
        t = new;
        t.e = new(bus, 300);
        t.tune();
        t.e.run();
        $display("覆盖 %0d / 40", hits(t.e.cov));
        if (t.e.sb.errors != 0) $fatal(1, "FAIL  发现 %0d 处不对", t.e.sb.errors);
        $display("PASS  300 笔全部对上");
        $finish;
    end
endmodule

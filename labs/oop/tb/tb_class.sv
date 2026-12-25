// 顶层只剩三件事：时钟、被测电路、启动测试。
`timescale 1ns/1ps
module tb_class;
    import fifo_pkg::*;

    logic clk = 1'b0;
    always #5 clk = ~clk;

    fifo_if bus (.clk(clk));

    fifo #(.WIDTH(8), .DEPTH(16)) dut (
        .clk      (clk),           .rst       (bus.rst),
        .in_valid (bus.in_valid),  .in_ready  (bus.in_ready),  .in_data  (bus.in_data),
        .out_valid(bus.out_valid), .out_ready (bus.out_ready), .out_data (bus.out_data)
    );

    string      name = "base";
    int         n    = 1000;
    base_test   t;
    corner_test c;
    talk_test   k;

    initial begin
        void'($value$plusargs("test=%s", name));
        void'($value$plusargs("n=%d", n));
        if ($test$plusargs("wave") != 0) begin   // make class WAVE=1
            $dumpfile("build/class.vcd");
            $dumpvars(0, tb_class);
        end
        case (name)                              // 名字到类的对照表，只能手写
            "base":   t = new;
            "corner": begin c = new; t = c; end
            "talk":   begin k = new; t = k; end
            default:  $fatal(1, "FAIL  没有叫 %s 的测试", name);
        endcase
        t.run(bus, name, n);
        $finish;
    end
endmodule

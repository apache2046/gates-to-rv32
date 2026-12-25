// 练习 axil_gpio 的测试台：先按次序试每个寄存器，再让五个通道随机停顿。规矩由 tb/axil_master.sv 盯着
`timescale 1ns/1ps
module tb_axil_gpio;
    logic        clk = 1'b0, rst = 1'b1;
    logic        awvalid, awready, wvalid, wready, bvalid, bready, arvalid, arready, rvalid, rready;
    logic [31:0] awaddr, wdata, araddr, rdata;
    logic [3:0]  wstrb;
    logic [1:0]  bresp, rresp;
    logic [31:0] pins_in = 32'h1234_5678, pins_out;
    always #5 clk = ~clk;
    axil_gpio dut (.*);
    axil_master #(.NAME("axil_gpio")) m (.*);

    logic [31:0] got, book = 32'd0, d;
    logic [1:0]  code;
    logic [3:0]  s;
    string       step = "复位之后";

    task automatic wr(input logic [31:0] a, input logic [31:0] v, input logic [3:0] strb, input logic [1:0] want);
        fork m.aw(a); m.w(v, strb); m.b(code); join
        if (code !== want) $fatal(1, "FAIL  axil_gpio：%s，写 0x%h 的响应是 %b，应当是 %b", step, a, code, want);
    endtask
    task automatic rd(input logic [31:0] a, input logic [31:0] v, input logic [1:0] want);
        m.read(a, got, code);
        if (code !== want) $fatal(1, "FAIL  axil_gpio：%s，读 0x%h 的响应是 %b，应当是 %b", step, a, code, want);
        if (want == 2'b00 && got !== v) $fatal(1, "FAIL  axil_gpio：%s，读 0x%h 得到 %h，应当是 %h", step, a, got, v);
    endtask
    // 最后一段用：引脚每个周期都在变，记下每个地址被收下的时候引脚是几
    logic        moving = 1'b0;
    logic [31:0] seen [0:99];
    int          asked = 0;
    always @(negedge clk) if (moving) pins_in = pins_in + 32'd1;
    always @(posedge clk) if (moving && arvalid && arready && asked < 100) begin
        seen[asked] = pins_in;
        asked       = asked + 1;
    end
    task automatic pins();
        if (pins_out !== book) $fatal(1, "FAIL  axil_gpio：%s，pins_out = %h，应当是 %h", step, pins_out, book);
    endtask

    initial begin
        $dumpfile("build/ex_axil_gpio.vcd");
        $dumpvars(0, tb_axil_gpio);
        repeat (2) @(posedge clk);
        @(negedge clk) rst = 1'b0;
        rd(32'h0, 32'd0, 2'b00);
        step = "写 OUT";             wr(32'h0, 32'h0000_00ff, 4'hf, 2'b00); book = 32'h0000_00ff; pins(); rd(32'h0, book, 2'b00);
        step = "只写 OUT 的一个字节"; wr(32'h0, 32'haaaa_aaaa, 4'b0100, 2'b00); book = 32'h00aa_00ff; pins();
        step = "TOGGLE";             wr(32'h8, 32'h0000_000f, 4'hf, 2'b00); book = 32'h00aa_00f0; pins();
        step = "TOGGLE 只选一个字节"; wr(32'h8, 32'hffff_ffff, 4'b1000, 2'b00); book = 32'hffaa_00f0; pins();
        step = "读 IN";              rd(32'h4, 32'h1234_5678, 2'b00);
        step = "写 IN";              wr(32'h4, 32'd0, 4'hf, 2'b00); pins();
        step = "不存在的寄存器";      wr(32'hc, 32'd0, 4'hf, 2'b10); pins(); rd(32'h20, 32'd0, 2'b10);

        step = "随机停顿";
        m.stall = 60;
        for (int k = 0; k < 2; k++) begin
            m.shy = (k == 1);
            fork
                for (int i = 0; i < 150; i++) m.aw(i % 3 == 0 ? 32'h8 : 32'h0);
                for (int i = 0; i < 150; i++) begin
                    d = $random(m.seed); s = 4'($random(m.seed));
                    for (int b = 0; b < 4; b++)
                        if (s[b]) book[8*b +: 8] = (i % 3 == 0) ? book[8*b +: 8] ^ d[8*b +: 8] : d[8*b +: 8];
                    m.w(d, s);
                end
                for (int i = 0; i < 150; i++) begin logic [1:0] bc; m.b(bc); end
                for (int i = 0; i < 150; i++) m.ar(32'h4);
                for (int i = 0; i < 150; i++) begin m.r(got, code); if (got !== pins_in) $fatal(1, "FAIL  axil_gpio：随机停顿时读 IN 得到 %h", got); end
            join
            pins();
        end
        rd(32'h0, book, 2'b00);
        step = "读 TOGGLE";          rd(32'h8, 32'd0, 2'b00);

        // rvalid 举着的时候 rdata 不许跟着引脚变（规矩检查器盯着）；读到的要是收下地址前后几个周期里引脚的样子
        step = "引脚每个周期都在变，读 IN";
        moving = 1'b1;
        fork
            for (int i = 0; i < 100; i++) m.ar(32'h4);
            for (int i = 0; i < 100; i++) begin
                m.r(got, code);
                if (got - (seen[i] - 32'd4) > pins_in - (seen[i] - 32'd4))
                    $fatal(1, "FAIL  axil_gpio：%s，得到 %h；收下地址的时候是 %h，现在是 %h", step, got, seen[i], pins_in);
            end
        join
        $display("PASS  axil_gpio");
        $finish;
    end
    initial begin
        #400_000;
        $fatal(1, "FAIL  axil_gpio：等太久了，有一个通道一直没有握手");
    end
endmodule

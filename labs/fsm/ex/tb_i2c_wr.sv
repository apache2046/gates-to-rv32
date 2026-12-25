// i2c_wr 的测试台：线上挂着一个地址是 0x50 的从设备模型。它只看 SCL、SDA 两根线，
// 认起始和停止、收字节、给应答，并且盯着一条规矩：SCL 为高的时候 SDA 不许动，除非是起始或停止。
`timescale 1ns/1ps
module tb_i2c_wr;
    localparam int         QUARTER = 4;
    localparam logic [6:0] MY_ADDR = 7'h50;

    logic       clk = 1'b0;
    logic       rst, start, busy, done, nack, scl_low, sda_low;
    logic [6:0] addr;
    logic [7:0] data;

    logic slave_low = 1'b0;                 // 从设备把 SDA 拉低（应答）
    wire  scl = !scl_low;                   // 没有人拉低，就由上拉电阻拉高
    wire  sda = !(sda_low || slave_low);

    i2c_wr #(.QUARTER(QUARTER)) dut (.clk, .rst, .start, .addr, .data, .busy, .done, .nack,
                                     .scl_low, .sda_low, .sda);

    always #5 clk = ~clk;

    int         bad = 0, starts = 0, stops = 0;
    int         nbits = 0;                  // 从设备眼里：这个字节已经收了几位（9 表示正在应答）
    int         nbytes = 0;
    logic       in_frame = 1'b0, selected = 1'b0, refuse_data = 1'b0;
    logic [7:0] sh, first, second;

    task automatic fail(input string what);
        if (bad < 4) $display("  %0t ns：%s", $time, what);
        bad++;
    endtask

    // ── 从设备 ──
    always @(negedge sda) if (scl === 1'b1 && !rst) begin       // 起始：SCL 高，SDA 掉下来
        if (in_frame) fail("传输的中间，SCL 为高时 SDA 掉了下来");
        in_frame = 1'b1;
        starts++;
        nbits = 0; nbytes = 0; selected = 1'b0;
    end
    always @(posedge sda) if (scl === 1'b1 && !rst) begin       // 停止：SCL 高，SDA 升上去
        if (in_frame && nbits != 1)
            fail($sformatf("停止来得不是时候：这个字节才收了 %0d 位", nbits - 1));
        in_frame = 1'b0;
        stops++;
    end
    always @(posedge scl) if (in_frame) begin                   // SCL 上升沿收一位
        if (nbits < 8) sh = {sh[6:0], sda};
        nbits++;                                                // 第 9 个上升沿是应答
    end
    always @(negedge scl) if (in_frame) begin                   // 下降沿：该应答就拉低，应答完就松手
        if (nbits == 8) begin
            nbytes++;
            if (nbytes == 1) begin
                first     = sh;
                selected  = (sh == {MY_ADDR, 1'b0});
                slave_low <= selected;
            end else begin
                second    = sh;
                slave_low <= selected && !refuse_data;
            end
        end else if (nbits == 9) begin
            slave_low <= 1'b0;
            nbits = 0;
        end
    end

    // ── 做一次传输，再核对 ──
    task automatic one(input logic [6:0] a, input logic [7:0] d, input logic refuse);
        int   k, s0, p0;
        logic want_nack;
        refuse_data = refuse;
        s0 = starts; p0 = stops;
        @(negedge clk);
        addr = a; data = d; start = 1'b1;
        @(negedge clk) start = 1'b0;
        addr = 7'($urandom); data = 8'($urandom);       // 收下之后再变，不该有影响
        k = 0;
        while (!done && k < 100 * QUARTER) begin
            @(negedge clk);
            k++;
        end
        want_nack = (a != MY_ADDR) || refuse;
        if (!done)                   fail($sformatf("地址 0x%h：等了 %0d 个周期也没有 done", a, k));
        else if (nack !== want_nack) fail($sformatf("地址 0x%h：nack=%b，应当是 %b", a, nack, want_nack));
        repeat (3) @(negedge clk);
        if (starts != s0 + 1)        fail($sformatf("应当有一次起始，看到 %0d 次", starts - s0));
        if (stops != p0 + 1)         fail($sformatf("应当有一次停止，看到 %0d 次", stops - p0));
        if (nbytes != (a == MY_ADDR ? 2 : 1))
            fail($sformatf("地址 0x%h：线上走了 %0d 个字节，应当是 %0d 个", a, nbytes, a == MY_ADDR ? 2 : 1));
        else begin
            if (first !== {a, 1'b0}) fail($sformatf("第一个字节是 0x%h，应当是 0x%h", first, {a, 1'b0}));
            if (a == MY_ADDR && second !== d) fail($sformatf("从设备收到 0x%h，应当是 0x%h", second, d));
        end
        if (busy || scl !== 1'b1 || sda !== 1'b1) fail("传输结束之后，两根线都应当松开");
    endtask

    initial begin
        $timeformat(-9, 0, "", 0);
        $dumpfile("build/i2c_wr.vcd");
        $dumpvars(0, tb_i2c_wr);
        rst = 1'b1; start = 1'b0; addr = 7'h00; data = 8'h00;
        repeat (3) @(negedge clk);
        rst = 1'b0;
        one(7'h50, 8'hA3, 1'b0);
        one(7'h51, 8'h3C, 1'b0);                        // 没有这个设备，不会有应答
        one(7'h50, 8'h0F, 1'b1);                        // 地址对，但从设备不收数据
        for (int i = 0; i < 300 && bad == 0; i++)
            one($urandom_range(0, 3) == 0 ? 7'($urandom) : MY_ADDR, 8'($urandom), $urandom_range(0, 7) == 0);
        if (bad != 0) begin
            $display("FAIL  i2c_wr：线上的样子不合规矩，或者数据不对");
            $fatal(1);
        end
        $display("PASS  i2c_wr：%0d 次传输，起始、停止、应答和数据都对", starts);
        $finish;
    end
endmodule

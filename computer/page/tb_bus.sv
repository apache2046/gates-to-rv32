// 量一张表给页面用：从 PSRAM 读、往 PSRAM 写、从 flash 读，1 到 64 个字，各要几个周期、几条命令、片选一次最长低几个周期。
// 每一行：  种类（pr pw fr） 几个字  几个周期  几条命令  片选最长低了几个周期。接线和 tb/tb_qspi_mem.sv 一样
`timescale 1ns/1ps
module tb_bus;
    logic           clk = 1'b0, rst = 1'b1, vcc = 1'b0;
    mbus_pkg::req_t req;
    mbus_pkg::rsp_t rsp;
    logic           sck;
    logic [1:0]     cs_n;
    logic [3:0]     io_o, io_oe, io_i;
    always #20 clk = ~clk;
    mbus_master #(.NAME("主设备"), .SEED(5)) m (.clk, .rst, .req, .rsp);
    qspi_mem dut (.clk, .rst, .req, .rsp, .sck, .cs_n, .io_o, .io_oe, .io_i);

    wire        #(6.0) w_sck   = sck;
    wire        #(6.5) w_fcs_n = cs_n[0];
    wire        #(5.5) w_rcs_n = cs_n[1];
    wire  [3:0] #(5.0) w_o     = io_o;
    wire  [3:0] #(5.0) w_oe    = io_oe;
    wire  [3:0] bus;
    for (genvar i = 0; i < 4; i++) begin : g_pin
        assign bus[i] = w_oe[i] ? w_o[i] : 1'bz;
    end
    pullup (bus[2]);
    pullup (bus[3]);
    assign #(3.0) io_i = bus;
    flash_w25q128 #(.WORDS(32768)) u2 (.p1_cs_n(w_fcs_n), .p2_do_io1(bus[1]), .p3_wp_n_io2(bus[2]), .p4_gnd(1'b0),
                                       .p5_di_io0(bus[0]), .p6_clk(w_sck), .p7_hold_n_io3(bus[3]), .p8_vcc(vcc));
    psram_aps6404l u3 (.p1_ce_n(w_rcs_n), .p2_so_sio1(bus[1]), .p3_sio2(bus[2]), .p4_vss(1'b0),
                       .p5_si_sio0(bus[0]), .p6_clk(w_sck), .p7_sio3(bus[3]), .p8_vdd(vcc));

    int low = 0, longest = 0, sofar;                      // PSRAM 的片选连着低了几个周期。flash 读完不放开，不能算在一起
    always @(posedge clk) begin
        low <= !cs_n[1] ? low + 1 : 0;
        if (low > longest) longest = low;
    end
    task automatic settle();
        repeat (4) @(posedge clk);
        longest = 0;
    endtask

    int seed = 77;
    initial begin
        #1000 vcc = 1'b1;
        #1000 for (int i = 0; i < 32768; i++) u2.mem[i] = $random(seed);
        u2.asleep = 1'b1;
        repeat (4) @(posedge clk);
        @(negedge clk) rst = 1'b0;
        m.read(32'h3000_0000, 1);                         // 等它开机
        for (int n = 1; n <= 64; n++) begin
            m.fill(n, 1'b0);
            settle(); sofar = u3.commands;
            m.write(32'h3000_4000, n); repeat (6) @(posedge clk);
            $display("pw %3d %4d %3d %4d", n, m.t_last - m.t_req, u3.commands - sofar, longest);
            settle(); sofar = u3.commands;
            m.read(32'h3000_4000, n); repeat (6) @(posedge clk);
            for (int i = 0; i < n; i++) if (m.rbuf[i] !== m.wbuf[i]) $fatal(1, "FAIL  tb_bus：读回来的不对");
            $display("pr %3d %4d %3d %4d", n, m.t_last - m.t_req, u3.commands - sofar, longest);
            settle(); sofar = u2.commands;               // 前面刚碰过 PSRAM，所以 flash 每次都要从命令开始
            m.read(32'h2000_1000, n);
            $display("fr %3d %4d %3d %4d", n, m.t_last - m.t_req, u2.commands - sofar, 0);
        end
        $display("PASS  tb_bus：1 – 64 个字，每一种都量过了");
        $finish;
    end
endmodule

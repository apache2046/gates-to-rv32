// debug_module 的测试台。直接在 DMI 上读写，不经过 JTAG；处理器是假的（fake_core.sv），总线那头是一块真的 mbus_ram，中间夹一个慢性子。
`timescale 1ns/1ps
module tb_dm;
    logic clk = 1'b0, rst = 1'b1;
    always #5 clk = ~clk;

    logic        ndmreset, dmi_valid = 1'b0, dmi_write = 1'b0;
    logic [6:0]  dmi_addr = 7'd0;
    logic [31:0] dmi_wdata = 32'd0, dmi_rdata;
    logic        dbg_haltreq, dbg_resumereq, dbg_halted, dbg_cmd_valid, dbg_cmd_ready, dbg_rsp_valid, dbg_rsp_err;
    logic [31:0] dbg_rsp_data;
    sys_pkg::dbg_cmd_t dbg_cmd;
    mbus_pkg::req_t m_req, s_req;
    mbus_pkg::rsp_t m_rsp, s_rsp;
    logic        bus_rst;
    assign bus_rst = rst || ndmreset;

    debug_module dut (.*);
    fake_core  core (.clk, .rst(bus_rst), .haltreq(dbg_haltreq), .resumereq(dbg_resumereq), .halted(dbg_halted), .cmd_valid(dbg_cmd_valid),
                     .cmd_ready(dbg_cmd_ready), .cmd(dbg_cmd), .rsp_valid(dbg_rsp_valid), .rsp_data(dbg_rsp_data), .rsp_err(dbg_rsp_err));
    logic lazy = 1'b1;
    mbus_watch #(.NAME("调试模块")) w (.clk, .rst(bus_rst), .req(m_req), .rsp(m_rsp));
    mbus_lazy  #(.PCT(50)) slow (.clk, .rst(bus_rst), .on(lazy), .up_req(m_req), .up_rsp(m_rsp), .dn_req(s_req), .dn_rsp(s_rsp));
    mbus_ram   #(.WORDS(256)) ram (.clk, .rst(bus_rst), .req(s_req), .rsp(s_rsp));

    // ───────────────────────── DMI ─────────────────────────
    localparam logic [6:0] DATA0 = 7'h04, DATA1 = 7'h05, DMCONTROL = 7'h10, DMSTATUS = 7'h11, HARTINFO = 7'h12, ABSTRACTCS = 7'h16, COMMAND = 7'h17,
                           ABSTRACTAUTO = 7'h18, SBCS = 7'h38, SBADDRESS0 = 7'h39, SBDATA0 = 7'h3c, HALTSUM0 = 7'h40;
    int seed = 3;
    logic [31:0] got;
    task automatic wr(input logic [6:0] a, input logic [31:0] d);
        @(negedge clk) begin dmi_valid = 1'b1; dmi_write = 1'b1; dmi_addr = a; dmi_wdata = d; end
        @(negedge clk) begin dmi_valid = 1'b0; dmi_wdata = 32'hxxxx_xxxx; end
    endtask
    task automatic rd(input logic [6:0] a);
        @(negedge clk) begin dmi_valid = 1'b1; dmi_write = 1'b0; dmi_addr = a; end
        #4 got = dmi_rdata;
        @(negedge clk) dmi_valid = 1'b0;
    endtask
    task automatic check(input string what, input logic [31:0] is, input logic [31:0] ought);
        if (is !== ought) $fatal(1, "FAIL  %0d ns：%s 是 %h，应当是 %h", $time, what, is, ought);
    endtask
    task automatic rd_is(input string what, input logic [6:0] a, input logic [31:0] ought);
        rd(a);
        check(what, got, ought);
    endtask

    // 等 dmstatus 里的某一位变成 1
    task automatic until_(input string what, input int b);
        for (int i = 0; i < 60; i++) begin
            rd(DMSTATUS);
            if (got[b]) i = 1000;
            else if (i == 59) $fatal(1, "FAIL  %0d ns：等不到 %s，dmstatus = %h", $time, what, got);
        end
    endtask

    // 一条抽象命令：发出去，等 busy 落下，看 cmderr
    localparam logic [31:0] GPR = 32'h0022_1000, CSR = 32'h0022_0000, PUT = 32'h0001_0000, MEM8 = 32'h0200_0000, MEM16 = 32'h0210_0000, MEM32 = 32'h0220_0000, NEXT = 32'h0008_0000;
    logic [2:0] err;
    task automatic finish_command();
        got = 32'h1000;
        for (int i = 0; i < 60 && got[12]; i++) rd(ABSTRACTCS);
        if (got[12]) $fatal(1, "FAIL  %0d ns：抽象命令一直做不完", $time);
        err = got[10:8];
        if (err != 3'd0) wr(ABSTRACTCS, 32'h0000_0700);
    endtask
    task automatic command(input logic [31:0] c, input logic [2:0] ought);
        wr(COMMAND, c);
        finish_command();
        if (err !== ought) $fatal(1, "FAIL  %0d ns：命令 %h 的 cmderr 是 %0d，应当是 %0d", $time, c, err, ought);
    endtask

    logic [31:0] a, d;
    logic [1:0]  size;
    int          before_, n;
    logic [7:0]  bytes [0:1023];                             // 总线上那块 RAM 应当是什么样，一个字节一个字节地记
    initial begin
        $dumpfile("build/dm.vcd");
        $dumpvars(0, tb_dm);
        for (int i = 0; i < 32; i++)  core.gpr[i] = i == 0 ? 32'd0 : $random(seed);
        for (int i = 0; i < 4; i++)   core.csr[i] = $random(seed);
        for (int i = 0; i < 256; i++) begin
            core.mem[i] = $random(seed);
            ram.mem[i]  = $random(seed);
            {bytes[4*i+3], bytes[4*i+2], bytes[4*i+1], bytes[4*i]} = ram.mem[i];
        end
        repeat (3) @(posedge clk);
        @(negedge clk) rst = 1'b0;

        // ── 1. 没有 dmactive，什么都不认 ──
        rd_is("dmcontrol", DMCONTROL, 32'd0);
        wr(DMCONTROL, 32'h8000_0000);
        wr(DATA0, 32'h5555_5555);
        repeat (10) @(posedge clk);
        if (dbg_haltreq) $fatal(1, "FAIL  dmactive 是 0，haltreq 却起了作用");
        rd_is("data0", DATA0, 32'd0);
        wr(DMCONTROL, 32'hffff_ffc1);                        // 问有多少颗处理器：选择位全写 1，读回来全是 0，说明只有一颗
        rd_is("dmcontrol", DMCONTROL, 32'h0000_0001);
        rd(DMSTATUS);
        check("dmstatus 的版本和口令位", {24'd0, got[7:0]}, 32'h83);
        rd_is("没有实现的寄存器", HARTINFO, 32'd0);
        rd_is("abstractcs", ABSTRACTCS, 32'h0000_0002);
        wr(DMCONTROL, 32'h1000_0001);                        // 知道它复位过了
        until_("running", 11);

        // ── 2. 没停的时候不能执行命令；停；读写寄存器和 CSR ──
        command(GPR | 32'd5, 3'd4);
        wr(DMCONTROL, 32'h8000_0001);
        until_("halted", 9);
        rd_is("haltsum0", HALTSUM0, 32'd1);
        for (int i = 0; i < 32; i++) begin
            command(GPR | i, 3'd0);
            rd_is("读出来的寄存器", DATA0, core.gpr[i]);
        end
        wr(DATA0, 32'h0bad_cafe);
        command(PUT | GPR | 32'd9, 3'd0);
        check("写进去的寄存器", core.gpr[9], 32'h0bad_cafe);
        command(CSR | 32'h7b1, 3'd0);
        rd_is("读出来的 CSR", DATA0, core.csr[1]);
        command(CSR | 32'h180, 3'd3);                        // 没有这个 CSR：必须是 3，不能是 2
        command(32'h0022_1020, 3'd3);                        // 浮点寄存器，也没有
        command(32'h0032_1005, 3'd2);                        // 64 位的读：不支持
        command(32'h0020_1005, 3'd0);                        // transfer = 0：什么也不传，也不算错
        command(32'h0100_0000, 3'd2);                        // Quick Access：不支持
        command(32'h0026_1005, 3'd2);                        // postexec：没有 Program Buffer

        // ── 3. 出过错之后，后面的命令一律不执行 ──
        wr(COMMAND, CSR | 32'h180);
        repeat (20) @(posedge clk);
        before_ = core.commands;
        wr(COMMAND, GPR | 32'd3);
        repeat (20) @(posedge clk);
        if (core.commands != before_) $fatal(1, "FAIL  cmderr 还没有清掉，命令却执行了");
        finish_command();
        check("cmderr", {29'd0, err}, 32'd3);

        // ── 4. 通过处理器读写存储器：三种宽度，地址自己往前走 ──
        for (int i = 0; i < 200; i++) begin
            size = 2'($unsigned($random(seed)) % 3);
            a    = 32'h8000_0000 + (($random(seed) & 32'h3ff) & ~((32'd1 << size) - 32'd1));
            wr(DATA1, a);
            if ($random(seed) & 1) begin
                d = $random(seed);
                wr(DATA0, d);
                command(MEM8 | {10'd0, size, 20'd0} | PUT | NEXT, 3'd0);
                case (size)
                    2'd0:    check("写进去的字节", {24'd0, core.mem[a[9:2]][8 * a[1:0] +: 8]}, {24'd0, d[7:0]});
                    2'd1:    check("写进去的半字", {16'd0, core.mem[a[9:2]][16 * a[1] +: 16]}, {16'd0, d[15:0]});
                    default: check("写进去的字", core.mem[a[9:2]], d);
                endcase
            end else begin
                command(MEM8 | {10'd0, size, 20'd0} | NEXT, 3'd0);
                d = core.mem[a[9:2]] >> (8 * a[1:0]);
                rd_is("读出来的存储器", DATA0, size == 2'd0 ? d & 32'hff : size == 2'd1 ? d & 32'hffff : d);
            end
            rd_is("走过之后的地址", DATA1, a + (32'd1 << size));
        end
        wr(DATA1, 32'h9000_0000);
        command(MEM32, 3'd5);
        rd_is("出错之后地址不动", DATA1, 32'h9000_0000);

        // ── 5. abstractauto：读一次 data0，就顺手把命令再执行一遍。等不及就来读，要得到 cmderr = 1 ──
        wr(DATA1, 32'h8000_0100);
        command(MEM32 | NEXT, 3'd0);
        wr(ABSTRACTAUTO, 32'd1);
        for (int i = 0; i < 8; i++) begin
            rd_is("连着读的第几个字", DATA0, core.mem[64 + i]);
            repeat (15) @(posedge clk);
        end
        rd(DATA0);
        rd(DATA0);                                          // 上一条还没有做完
        finish_command();
        check("太早来读 data0 的 cmderr", {29'd0, err}, 32'd1);
        wr(ABSTRACTAUTO, 32'd0);

        // ── 6. 放开、单步 ──
        core.step = 1'b1;
        before_ = core.resumed;
        wr(DMCONTROL, 32'h4000_0001);
        until_("resumeack", 17);
        until_("halted", 9);
        check("放开的次数", core.resumed - before_, 32'd1);
        rd(DMSTATUS);
        if (!got[17]) $fatal(1, "FAIL  走完一步又停下了，resumeack 却不见了");
        core.step = 1'b0;
        wr(DMCONTROL, 32'h4000_0001);
        rd(DMSTATUS);
        if (got[17] && dbg_halted) $fatal(1, "FAIL  %0d ns：处理器还停着，resumeack 就已经是 1：那是上一次留下的", $time);
        until_("running", 11);
        wr(DMCONTROL, 32'hc000_0001);                        // 两样都要：规范说停优先
        until_("halted", 9);

        // ── 7. 复位系统，并且要求一出来就停在第一条指令 ──
        wr(DMCONTROL, 32'h8000_0003);
        rd(DMSTATUS);
        if (!got[13] || got[9] || got[11]) $fatal(1, "FAIL  复位的时候处理器应当是“不在”，dmstatus = %h", got);
        repeat (5) @(posedge clk);
        wr(DMCONTROL, 32'h8000_0001);
        until_("halted", 9);
        rd(DMSTATUS);
        if (!got[19]) $fatal(1, "FAIL  处理器复位过了，havereset 却是 0");
        wr(DMCONTROL, 32'h9000_0001);
        rd(DMSTATUS);
        if (got[19]) $fatal(1, "FAIL  havereset 清不掉");

        // ── 8. 系统总线：处理器跑着的时候读写内存，三种宽度 ──
        wr(DMCONTROL, 32'h4000_0001);
        until_("running", 11);
        rd(SBCS);
        check("sbcs", got, 32'h2004_0407);
        for (int i = 0; i < 300; i++) begin
            size = 2'($unsigned($random(seed)) % 3);
            a    = ($random(seed) & 32'h3ff) & ~((32'd1 << size) - 32'd1);
            if ($random(seed) & 1) begin
                d = $random(seed);
                wr(SBCS, 32'h0001_0000 | {13'd0, 1'b0, size, 16'd0} << 1);
                wr(SBADDRESS0, a);
                wr(SBDATA0, d);
                for (int k = 0; k < (1 << size); k++) bytes[a + k] = d[8*k +: 8];
            end else begin
                wr(SBCS, 32'h0011_0000 | {13'd0, 1'b0, size, 16'd0} << 1);
                wr(SBADDRESS0, a);
            end
            got = 32'h0020_0000;
            while (got[21]) rd(SBCS);
            check("sbcs 里的错误", {29'd0, got[14:12]}, 32'd0);
            if (got[20]) begin
                rd(SBDATA0);
                for (int k = 0; k < (1 << size); k++) check("总线上读到的字节", {24'd0, got[8*k +: 8]}, {24'd0, bytes[a + k]});
            end
            rd_is("走过之后的地址", SBADDRESS0, a + (32'd1 << size));
        end
        for (int i = 0; i < 256; i++) check("总线那头的 RAM", ram.mem[i], {bytes[4*i+3], bytes[4*i+2], bytes[4*i+1], bytes[4*i]});

        // ── 9. 系统总线的几种错 ──
        wr(SBCS, 32'h0014_0000);
        wr(SBADDRESS0, 32'd2);                               // 没有对齐
        rd(SBCS);
        check("没有对齐的 sberror", {29'd0, got[14:12]}, 32'd3);
        wr(SBCS, 32'h0016_7000);                             // 清掉；再问 64 位
        wr(SBADDRESS0, 32'd8);
        rd(SBCS);
        check("64 位的 sberror", {29'd0, got[14:12]}, 32'd4);
        wr(SBCS, 32'h0014_7000);
        wr(SBADDRESS0, 32'd4);
        wr(SBADDRESS0, 32'd8);                               // 上一次还没有做完
        rd(SBCS);
        if (!got[22]) $fatal(1, "FAIL  总线正忙，又来写地址，sbbusyerror 却是 0");
        repeat (40) @(posedge clk);
        rd_is("忙的时候写的地址不算", SBADDRESS0, 32'd4);
        wr(SBCS, 32'h0044_7000);
        rd(SBCS);
        check("都清掉以后的 sbcs", got, 32'h2004_0407);

        $display("PASS  dm：抽象命令执行了 %0d 条，系统总线访问了 300 次，处理器放开过 %0d 次", core.commands, core.resumed);
        $finish;
    end

    initial begin
        #2_000_000;
        $fatal(1, "FAIL  dm：等太久了");
    end
endmodule

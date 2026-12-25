// 练习 adapter 的测试台，不用改。左边随机地读写，右边是一块反应时快时慢的 RAM，中间那个口由规矩检查器盯着。
`timescale 1ns/1ps
module tb_mem2mbus;
    logic           clk = 1'b0, rst = 1'b1, mem_valid = 1'b0, mem_ready, lazy = 1'b0;
    logic [31:0]    mem_addr = 32'd0, mem_wdata = 32'd0, mem_rdata;
    logic [3:0]     mem_wstrb = 4'd0;
    mbus_pkg::req_t req, ram_req;
    mbus_pkg::rsp_t rsp, ram_rsp;
    always #5 clk = ~clk;

    mem2mbus dut (
        .clk, .rst, .mem_valid, .mem_ready, .mem_addr, .mem_wdata, .mem_wstrb, .mem_rdata,
        .a_valid(req.a_valid), .a_ready(rsp.a_ready), .a_addr(req.a_addr), .a_write(req.a_write), .a_len(req.a_len),
        .w_valid(req.w_valid), .w_ready(rsp.w_ready), .w_data(req.w_data), .w_strb(req.w_strb), .w_last(req.w_last),
        .r_valid(rsp.r_valid), .r_ready(req.r_ready), .r_data(rsp.r_data)
    );
    mbus_watch #(.NAME("mem2mbus")) watch (.clk, .rst, .req, .rsp);
    mbus_lazy u_lazy (.clk, .rst, .on(lazy), .up_req(req), .up_rsp(rsp), .dn_req(ram_req), .dn_rsp(ram_rsp));
    mbus_ram #(.WORDS(64), .LATENCY(2)) u_ram (.clk, .rst, .req(ram_req), .rsp(ram_rsp));

    int          seed = 1, cycles = 0;
    logic [31:0] model [0:63];
    initial begin
        $dumpfile("build/adapter.vcd");
        $dumpvars(0, tb_mem2mbus);
        for (int i = 0; i < 64; i++) begin model[i] = $random(seed); u_ram.mem[i] = model[i]; end
        repeat (4) @(posedge clk);
        @(negedge clk) rst = 1'b0;
        for (int n = 0; n < 2000; n++) begin
            lazy = (n >= 500);                                  // 先是痛快的 RAM，后来每个通道都随机卡住
            if ($random(seed) & 1) repeat (int'($unsigned($random(seed)) % 4)) @(negedge clk);
            mem_valid = 1'b1;
            mem_addr  = {24'h800000, 6'($random(seed)), 2'b00};
            mem_wstrb = ($random(seed) & 1) ? 4'($random(seed)) : 4'd0;
            mem_wdata = $random(seed);
            cycles    = 0;
            #1;
            while (mem_ready !== 1'b1) begin
                @(negedge clk) #1 cycles++;
                if (cycles > 500) $fatal(1, "FAIL  adapter：第 %0d 次访问，等了 500 个周期还没有 mem_ready", n);
            end
            if (mem_wstrb == 4'd0 && mem_rdata !== model[mem_addr[7:2]])
                $fatal(1, "FAIL  adapter：第 %0d 次访问，读 %h 得到 %h，应当是 %h", n, mem_addr, mem_rdata, model[mem_addr[7:2]]);
            for (int i = 0; i < 4; i++) if (mem_wstrb[i]) model[mem_addr[7:2]][8*i +: 8] = mem_wdata[8*i +: 8];
            @(negedge clk) mem_valid = 1'b0;
        end
        for (int i = 0; i < 64; i++)
            if (u_ram.mem[i] !== model[i]) $fatal(1, "FAIL  adapter：RAM 的第 %0d 个字是 %h，应当是 %h", i, u_ram.mem[i], model[i]);
        $display("PASS  adapter：2000 次访问，数据全对，没有违反规矩");
        $finish;
    end
endmodule

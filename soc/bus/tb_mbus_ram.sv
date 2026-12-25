// mbus_ram 的测试台：先慢慢读写几次，看清楚三个通道怎么走；再用随机停顿跑几百次，和账本核对
`timescale 1ns/1ps
module tb_mbus_ram;
    logic clk = 1'b0, rst = 1'b1;
    always #5 clk = ~clk;

    mbus_pkg::req_t req, req1;
    mbus_pkg::rsp_t rsp, rsp1;

    // u_ram 的第一拍要等 3 个周期；u_fast 只等 1 个周期，专门跑随机测试
    mbus_master #(.NAME("m"), .SEED(1))  m  (.clk, .rst, .req(req), .rsp(rsp));
    mbus_ram    #(.WORDS(256), .LATENCY(3)) u_ram (.clk, .rst, .req(req), .rsp(rsp));
    mbus_watch  #(.NAME("慢 RAM"))       w  (.clk, .rst, .req(req), .rsp(rsp));

    mbus_master #(.NAME("m1"), .SEED(2)) m1 (.clk, .rst, .req(req1), .rsp(rsp1));
    mbus_ram    #(.WORDS(256), .LATENCY(1)) u_fast (.clk, .rst, .req(req1), .rsp(rsp1));
    mbus_watch  #(.NAME("快 RAM"))       w1 (.clk, .rst, .req(req1), .rsp(rsp1));

    int t0;
    initial begin
        $dumpfile("build/mbus_ram.vcd");
        $dumpvars(0, tb_mbus_ram);
        repeat (2) @(posedge clk);
        @(negedge clk) rst = 1'b0;

        // 写 4 个字，再读回来
        for (int i = 0; i < 4; i++) begin m.wbuf[i] = 32'h1111_1111 * (i + 1); m.sbuf[i] = 4'hf; end
        m.write(32'h40, 4);
        $display("写 4 拍：请求到响应 %0d 个周期", m.t_last - m.t_req);
        m.read(32'h40, 4);
        $display("读 4 拍：第一拍等了 %0d 个周期，全部收完 %0d 个周期", m.t_first - m.t_req, m.t_last - m.t_req);
        for (int i = 0; i < 4; i++)
            if (m.rbuf[i] !== 32'h1111_1111 * (i + 1)) $fatal(1, "FAIL  读回来的第 %0d 个字是 %h", i, m.rbuf[i]);
        // 同样 4 个字，一个一个地读
        for (int i = 0; i < 4; i++) begin
            m.read(32'h40 + 32'(4 * i), 1);
            if (i == 0) t0 = m.t_req;
        end
        $display("拆成 4 次，每次读 1 拍：全部收完 %0d 个周期", m.t_last - t0);
        // 只改一个字节
        m.wbuf[0] = 32'h9999_ab99; m.sbuf[0] = 4'b0010;
        m.write(32'h44, 1);
        m.read(32'h44, 1);
        if (m.rbuf[0] !== 32'h2222_ab22) $fatal(1, "FAIL  只写一个字节之后，这个字是 %h", m.rbuf[0]);

        // 随机：两块 RAM 同时跑，停顿的概率 40%，不用的时候总线上全是 x
        m.win[0]  = 32'h0;  m.stall  = 40; m.messy  = 1'b1;
        m1.win[0] = 32'h0;  m1.stall = 40; m1.messy = 1'b1;
        fork
            m.traffic(400);
            m1.traffic(400);
        join
        $display("PASS  mbus_ram：%0d 次访问全部和账本一致，没有违反规矩", m.count + m1.count);
        $finish;
    end

    initial begin
        #2_000_000;
        $fatal(1, "FAIL  mbus_ram：等太久了，有一次访问没有走完");
    end
endmodule

// 测试台用的 mbus 主设备：代替处理器，按规矩发起访问。
//   read(地址, 拍数)、write(地址, 拍数)   数据放在 rbuf、wbuf / sbuf 里
//   traffic(n)                            先把自己的内存段写满，再做 n 次随机访问，每次都和自己的账本核对
//   stall                                 每个通道每个周期停顿的概率（百分之几）；0 = 能多快就多快
`timescale 1ns/1ps
module mbus_master #(
    parameter     NAME = "主设备",
    parameter int SEED = 1
) (
    input  logic           clk,
    input  logic           rst,
    output mbus_pkg::req_t req,
    input  mbus_pkg::rsp_t rsp
);
    // 三个通道的信号平铺在这里，波形里看得清楚
    logic        a_valid = 1'b0, a_write = 1'b0;
    logic [31:0] a_addr = 32'd0;
    logic [7:0]  a_len = 8'd0;
    logic        w_valid = 1'b0, w_last = 1'b0;
    logic [31:0] w_data = 32'd0;
    logic [3:0]  w_strb = 4'd0;
    logic        r_ready = 1'b0;
    logic        a_ready, w_ready, r_valid, r_err, r_last;
    logic [31:0] r_data;
    assign req = {a_valid, a_addr, a_write, a_len, w_valid, w_data, w_strb, w_last, r_ready};
    assign {a_ready, w_ready, r_valid, r_data, r_err, r_last} = rsp;

    int          stall = 0;
    logic        messy = 1'b0;               // 1：valid 为 0 的时候，内容给 x，谁偷看谁出错
    int          seed = SEED;
    logic [31:0] wbuf [0:255], rbuf [0:255];
    logic [3:0]  sbuf [0:255];
    int          got;                        // 这次访问收到了几拍响应
    int          errs;                       // 其中几拍带着 r_err
    int          cyc = 0;                    // 从复位结束数起的周期数
    int          t_req, t_first, t_last;     // 这次访问：请求举起、第一拍响应、最后一拍响应各在第几个周期
    int          count = 0;                  // 一共做完了几次访问

    always @(posedge clk) cyc <= rst ? 0 : cyc + 1;

    function automatic int dice(input int n);          // 0 … n-1
        dice = int'($unsigned($random(seed)) % n);
    endfunction
    function automatic logic go();                     // 这个周期动不动
        go = dice(100) >= stall;
    endfunction

    task automatic send_a(input logic [31:0] addr, input logic write, input int beats);
        while (!go()) @(negedge clk);
        a_valid = 1'b1; a_addr = addr; a_write = write; a_len = 8'(beats - 1);
        t_req = cyc;
        do @(posedge clk); while (!a_ready);
        @(negedge clk) a_valid = 1'b0;
        if (messy) begin a_addr = 'x; a_write = 'x; a_len = 'x; end
    endtask

    task automatic send_w(input int beats);
        for (int i = 0; i < beats; i++) begin
            while (!go()) @(negedge clk);
            w_valid = 1'b1; w_data = wbuf[i]; w_strb = sbuf[i]; w_last = (i == beats - 1);
            do @(posedge clk); while (!w_ready);
            @(negedge clk) w_valid = 1'b0;
            if (messy) begin w_data = 'x; w_strb = 'x; w_last = 'x; end
        end
        if (!messy) w_last = 1'b0;
    endtask

    task automatic recv();
        logic last;
        got = 0; errs = 0; last = 1'b0;
        r_ready = go();
        while (!last) begin
            @(posedge clk);
            if (r_valid && r_ready) begin
                if (got == 0) t_first = cyc;
                t_last = cyc;
                if (got < 256) rbuf[got] = r_data;
                got++;
                if (r_err) errs++;
                last = r_last;
            end
            @(negedge clk) r_ready = !last && go();
        end
        count++;
    endtask

    // 信号都在时钟下降沿上改。刚做完一次访问时正好停在下降沿上，下一次立刻就能开始，中间不空周期
    task automatic read(input logic [31:0] addr, input int beats);
        if (clk) @(negedge clk);
        fork
            send_a(addr, 1'b0, beats);
            recv();
        join
        if (got != beats) $fatal(1, "FAIL  %s 读 0x%h：要 %0d 拍，来了 %0d 拍", NAME, addr, beats, got);
    endtask

    task automatic write(input logic [31:0] addr, input int beats);
        if (clk) @(negedge clk);
        fork
            send_a(addr, 1'b1, beats);
            send_w(beats);
            recv();
        join
        if (got != 1) $fatal(1, "FAIL  %s 写 0x%h：应当只有一拍响应，来了 %0d 拍", NAME, addr, got);
    endtask

    // ── 随机访问，自己记账 ──
    logic [31:0] win [0:3];                  // 只归这个主设备用的几段内存，每段 64 个字
    int          nwin = 1;
    logic [31:0] hole = 32'd0;               // 一个没有人认领的地址；0 = 不试
    logic [31:0] book [0:255];               // 账本：第 k 段的第 i 个字应当是 book[64k + i]

    task automatic fill(input int beats, input logic partial);
        for (int i = 0; i < beats; i++) begin
            wbuf[i] = $random(seed);
            sbuf[i] = partial ? 4'($random(seed)) : 4'hf;
        end
    endtask

    task automatic traffic(input int n);
        int k, beats, at;
        for (k = 0; k < nwin; k++) begin                          // 先写满，账本才有底
            for (at = 0; at < 64; at += 16) begin
                fill(16, 1'b0);
                write(win[k] + 32'(at * 4), 16);
                for (int i = 0; i < 16; i++) book[64*k + at + i] = wbuf[i];
            end
        end
        repeat (n) begin
            beats = 1 << dice(5);                                  // 1、2、4、8、16 拍
            k     = dice(nwin);
            at    = dice(64 / beats) * beats;
            if (hole != 32'd0 && dice(12) == 0) begin              // 偶尔走错门：必须每一拍都报错，而且走得完
                if (dice(2) == 0) begin
                    read(hole, beats);
                    if (errs != beats) $fatal(1, "FAIL  %s 读没有人认领的 0x%h，%0d 拍里只有 %0d 拍报错", NAME, hole, beats, errs);
                end else begin
                    fill(beats, 1'b0);
                    write(hole, beats);
                    if (errs != 1) $fatal(1, "FAIL  %s 写没有人认领的 0x%h，没有报错", NAME, hole);
                end
            end else if (dice(2) == 0) begin
                fill(beats, 1'b1);
                write(win[k] + 32'(at * 4), beats);
                if (errs != 0) $fatal(1, "FAIL  %s 写 0x%h 报错", NAME, win[k] + at * 4);
                for (int i = 0; i < beats; i++)
                    for (int b = 0; b < 4; b++)
                        if (sbuf[i][b]) book[64*k + at + i][8*b +: 8] = wbuf[i][8*b +: 8];
            end else begin
                read(win[k] + 32'(at * 4), beats);
                if (errs != 0) $fatal(1, "FAIL  %s 读 0x%h 报错", NAME, win[k] + at * 4);
                for (int i = 0; i < beats; i++)
                    if (rbuf[i] !== book[64*k + at + i])
                        $fatal(1, "FAIL  %s 读 0x%h：得到 %h，应当是 %h", NAME, win[k] + (at + i) * 4, rbuf[i], book[64*k + at + i]);
            end
        end
    endtask
endmodule

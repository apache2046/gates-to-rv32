`timescale 1ns/1ps
// 同一串东西送进三条四级流水：全局停顿、各等各的、各等各的再加一个队列。
// 核对次序、一件不丢一件不多，比较各用了多少周期。
//   +seq=文件    不用随机的，照文件送：每行 “空几个周期 need0 need1 need2 need3”（十进制）
//   +log=文件    每个周期各级里是谁，交给画图脚本
module tb_elastic;
    localparam int N = 2000;
    logic clk = 1'b0, rst = 1'b1;
    always #5 clk = ~clk;

    logic [3:0][2:0] need [N];                      // 每件东西在每一级要几个周期
    int              gap  [N];                      // 它前面空几个周期
    int              count = N;

    logic             v [3], r [3], ov [3];         // 下标 0、1、2 就是三条流水线
    logic [15:0]      id [3], od [3];
    logic [3:0][2:0]  nd [3];
    logic [3:0]       busy [3];
    logic [3:0][15:0] what [3];
    string            name [3] = '{"全局停顿", "各等各的", "再加队列"};
    pipe_stall #(.W(16)) a (.clk, .rst, .in_valid(v[0]), .in_ready(r[0]), .in_data(id[0]), .in_need(nd[0]),
                            .out_valid(ov[0]), .out_data(od[0]), .busy(busy[0]), .what(what[0]));
    pipe_go    #(.W(16)) b (.clk, .rst, .in_valid(v[1]), .in_ready(r[1]), .in_data(id[1]), .in_need(nd[1]),
                            .out_valid(ov[1]), .out_data(od[1]), .busy(busy[1]), .what(what[1]));
    pipe_queue #(.W(16)) c (.clk, .rst, .in_valid(v[2]), .in_ready(r[2]), .in_data(id[2]), .in_need(nd[2]),
                            .out_valid(ov[2]), .out_data(od[2]), .busy(busy[2]), .what(what[2]));

    int    next [3], hold [3];                      // 下一件要送的；它还要空几个周期
    int    got  [3], last [3];                      // 收到了几件；最后一件是第几个周期出来的
    int    t = 0, f = 0, s, g, n0, n1, n2, n3;
    string file;

    // 送：各送各的，谁收得快谁先送完
    always_comb
        for (int k = 0; k < 3; k++) begin
            v[k]  = !rst && next[k] < count && hold[k] == 0;
            id[k] = 16'(next[k]);
            nd[k] = need[next[k] % N];
        end

    always @(posedge clk) if (!rst) begin
        t <= t + 1;
        for (int k = 0; k < 3; k++) begin
            if (f != 0) begin
                $fwrite(f, "%0d %0d", k, t);
                for (int j = 0; j < 4; j++) if (busy[k][j]) $fwrite(f, " %0d", what[k][j]); else $fwrite(f, " -");
                $fwrite(f, "\n");
            end
            if (v[k] && r[k]) begin
                next[k] <= next[k] + 1;
                hold[k] <= (next[k] + 1 < count) ? gap[next[k] + 1] : 0;
            end else if (hold[k] != 0) begin
                hold[k] <= hold[k] - 1;
            end
            if (ov[k]) begin
                if (od[k] !== 16'(got[k])) begin
                    $display("FAIL  %s：第 %0d 个周期出来的是第 %0d 件，应当是第 %0d 件", name[k], t, od[k], got[k]);
                    $fatal(1);
                end
                got[k]  <= got[k] + 1;
                last[k] <= t;
            end
        end
        if (t > 40 * count + 100) begin
            $display("FAIL  停住了：应当收到 %0d 件，三条流水线各收到 %0d、%0d、%0d 件", count, got[0], got[1], got[2]);
            $fatal(1);
        end
    end

    initial begin
        if ($value$plusargs("log=%s", file)) f = $fopen(file, "w");
        if ($value$plusargs("seq=%s", file)) begin
            s = $fopen(file, "r");
            count = 0;
            while ($fscanf(s, "%d %d %d %d %d", g, n0, n1, n2, n3) == 5) begin
                gap[count]  = g;
                need[count] = {n3[2:0], n2[2:0], n1[2:0], n0[2:0]};
                count++;
            end
        end else begin                              // 多数一个周期做完，五分之一要 2 – 6 个；来得也不总是连续
            for (int i = 0; i < N; i++) begin
                gap[i] = ($urandom % 4 == 0) ? $urandom % 4 : 0;
                for (int k = 0; k < 4; k++) need[i][k] = ($urandom % 5 == 0) ? 3'(2 + $urandom % 5) : 3'd1;
            end
        end
        for (int k = 0; k < 3; k++) begin
            next[k] = 0;
            got[k]  = 0;
            last[k] = 0;
            hold[k] = gap[0];
        end
        repeat (3) @(negedge clk);
        rst = 1'b0;
        while (got[0] < count || got[1] < count || got[2] < count) @(negedge clk);
        repeat (20) @(negedge clk);                 // 多出来的也要抓住
        for (int k = 0; k < 3; k++) $display("%s：%0d 件东西用了 %0d 个周期", name[k], count, last[k]);
        if (last[1] > last[0] || last[2] > last[1]) begin
            $display("FAIL  等得更聪明，却更慢了");
            $fatal(1);
        end
        $display("PASS  elastic");
        $finish;
    end
endmodule

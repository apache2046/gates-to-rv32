// 里程碑 3 的验收：4000 道题，核对结果；从收下题目到交出结果不许超过 64 个周期。两头都随机停顿
`timescale 1ns/1ps
module tb_compute;
    localparam int N     = 4000;
    localparam int LIMIT = 64;

    logic              clk = 1'b0, rst = 1'b1;
    logic              in_valid, in_ready, out_valid, out_ready = 1'b0;
    logic [15:0]       idx;
    calc_pkg::job_t    in_job, jobs [N];
    calc_pkg::result_t out_result, want;
    int                sent, bad_hs, n_got = 0, cycle = 0, since = 0, slowest = 0;
    logic              waiting = 1'b0;
    int                per [4];

    rand_src #(.WIDTH(16)) u_src (.clk, .rst, .pct(70), .limit(N), .valid(in_valid), .ready(in_ready), .data(idx), .sent);
    assign in_job = in_valid ? jobs[idx] : 'x;

    compute dut (.clk, .rst, .in_valid, .in_ready, .in_job, .out_valid, .out_ready, .out_result);

    hs_watch #(.NAME("out"), .WIDTH(35), .LIMIT(200)) u_watch (.clk, .rst, .valid(out_valid), .ready(out_ready), .data(out_result), .errors(bad_hs));

    always #5 clk = ~clk;
    always @(negedge clk) out_ready <= !rst && ($urandom_range(0, 9) < 6);

    function automatic string show(input calc_pkg::job_t j);
        show = $sformatf("%0d %s %0d", j.a, (j.op == calc_pkg::OP_ADD) ? "+" : (j.op == calc_pkg::OP_SUB) ? "-" : (j.op == calc_pkg::OP_MUL) ? "*" : "/", j.b);
    endfunction

    function automatic string signed_text(input calc_pkg::result_t r);
        if (r.neg) signed_text = $sformatf("-%0d", r.mag);
        else       signed_text = $sformatf("%0d", r.mag);
    endfunction

    // 标准答案：直接用仿真器的运算
    function automatic calc_pkg::result_t answer(input calc_pkg::job_t j);
        longint a, b, r;
        a = longint'(j.a);
        b = longint'(j.b);
        case (j.op)
            calc_pkg::OP_ADD: r = a + b;
            calc_pkg::OP_SUB: r = a - b;
            calc_pkg::OP_MUL: r = a * b;
            default:          r = (b == 0) ? 0 : a / b;
        endcase
        answer.status = j.status;
        answer.neg    = (r < 0);
        answer.mag    = 32'((r < 0) ? -r : r);
    endfunction

    always @(posedge clk) begin
        cycle++;
        if (!rst) begin
            if (waiting && out_valid === 1'b1) begin
                waiting = 1'b0;
                if (cycle - since > slowest) slowest = cycle - since;
            end
            if (waiting && cycle - since > LIMIT) $fatal(1, "FAIL  m3：%s 算了 %0d 个周期还没有结果", show(jobs[n_got]), LIMIT);
            if (in_valid && in_ready === 1'b1) begin
                waiting = 1'b1;
                since   = cycle;
            end
            if (out_valid === 1'b1 && out_ready) begin
                if (n_got >= sent + 1) $fatal(1, "FAIL  m3：还没有题目，就交出了结果");
                want = answer(jobs[n_got]);
                if (out_result.status !== want.status) $fatal(1, "FAIL  m3：第 %0d 道题的 status 应当是 %0d，原样传下去，现在是 %0d", n_got + 1, want.status, out_result.status);
                if (want.status == calc_pkg::OK && out_result !== want) begin
                    $display("  %s 应当是 %s，算出来的是 %s", show(jobs[n_got]), signed_text(want), signed_text(out_result));
                    $fatal(1, "FAIL  m3：前面 %0d 道都对", n_got);
                end
                if (want.status == calc_pkg::OK) per[jobs[n_got].op]++;
                n_got++;
            end
        end
    end

    initial begin
        for (int k = 0; k < 4; k++) per[k] = 0;
        for (int i = 0; i < N; i++) begin
            jobs[i].status = calc_pkg::OK;
            jobs[i].op     = calc_pkg::op_t'(i[1:0]);
            jobs[i].a      = ($urandom_range(0, 2) == 0) ? 16'($urandom_range(0, 20)) : 16'($urandom);
            jobs[i].b      = ($urandom_range(0, 2) == 0) ? 16'($urandom_range(0, 20)) : 16'($urandom);
            if (i >= 4 && i < 8)  begin jobs[i].a = 16'hffff; jobs[i].b = 16'hffff; end
            if (i >= 8 && i < 12) begin jobs[i].a = 16'd0;    jobs[i].b = 16'hffff; end
            if (i < 4)            begin jobs[i].a = 16'd12;   jobs[i].b = 16'd34;   end
            if (i >= 20 && $urandom_range(0, 9) == 0) jobs[i].status = calc_pkg::status_t'($urandom_range(1, 3));
            if (jobs[i].op == calc_pkg::OP_DIV && jobs[i].b == 16'd0 && jobs[i].status == calc_pkg::OK) jobs[i].status = calc_pkg::DIV_ZERO;
        end
        repeat (3) @(negedge clk);
        rst = 1'b0;
        for (int t = 0; t < N * 100 && n_got < N; t++) begin
            @(negedge clk);
            if (t == 2000 && sent == 0) $fatal(1, "FAIL  m3：2000 个周期里一道题也没有收下，in_ready 一直是 0");
        end
        repeat (50) @(negedge clk);
        if (n_got < N) $fatal(1, "FAIL  m3：%0d 道题只交了 %0d 个结果", N, n_got);
        if (bad_hs != 0) $fatal(1, "FAIL  m3：握手的规矩破了 %0d 次", bad_hs);
        $display("PASS  m3：加 %0d、减 %0d、乘 %0d、除 %0d 道全对，最慢的一道用了 %0d 个周期", per[0], per[1], per[2], per[3], slowest);
        $finish;
    end
endmodule

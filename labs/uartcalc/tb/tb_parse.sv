// 里程碑 2 的验收：3000 道随机的题，字符一个一个送给 parse，和测试台自己读出来的逐题核对。
// 两头都随机停顿。测试台先把一道题的字符攒成一整串再读，和电路的读法不同，不会错成一样。
`timescale 1ns/1ps
module tb_parse;
    localparam int N    = 3000;
    localparam int ROOM = 65536;

    logic           clk = 1'b0, rst = 1'b1;
    logic           in_valid, in_ready, in_bad, out_valid, out_ready = 1'b0;
    logic [7:0]     in_char;
    logic [15:0]    idx;                                // 正在送第几个字符
    calc_pkg::job_t out_job;

    logic [8:0]     text [ROOM];                        // {坏了, 字符}
    int             n_text = 0;
    calc_pkg::job_t want [N];                           // 应当交出来的题
    string          said [N];                           // 那道题原来的字符，报错时打印
    int             n_want = 0, n_got = 0, sent, bad_hs;

    rand_src #(.WIDTH(16)) u_src (.clk, .rst, .pct(80), .limit(n_text), .valid(in_valid), .ready(in_ready), .data(idx), .sent);
    assign in_char = in_valid ? text[idx][7:0] : 8'hxx;
    assign in_bad  = in_valid ? text[idx][8]   : 1'bx;

    parse dut (.clk, .rst, .in_valid, .in_ready, .in_char, .in_bad, .out_valid, .out_ready, .out_job);

    hs_watch #(.NAME("out"), .WIDTH(36), .LIMIT(200)) u_watch (.clk, .rst, .valid(out_valid), .ready(out_ready), .data(out_job), .errors(bad_hs));

    always #5 clk = ~clk;
    always @(negedge clk) out_ready <= !rst && ($urandom_range(0, 9) < 6);

    // ── 出题 ──
    function automatic string number();                 // 多半不超过 65535，偶尔带前导 0，偶尔太大
        case ($urandom_range(0, 11))
            0:       number = $sformatf("%0d", $urandom_range(65530, 65541));
            1:       number = $sformatf("%0d%0d", $urandom_range(1, 99999), $urandom_range(0, 9999999));
            2:       number = $sformatf("00%0d", $urandom_range(0, 65535));
            3, 4, 5: number = $sformatf("%0d", $urandom_range(0, 9));
            default: number = $sformatf("%0d", $urandom_range(0, 65535));
        endcase
    endfunction

    function automatic string pick(input string letters);
        int k;
        k    = $urandom_range(0, letters.len() - 1);
        pick = letters.substr(k, k);
    endfunction

    function automatic string gap();
        gap = ($urandom_range(0, 9) == 0) ? pick(" \r\n") : "";
    endfunction

    function automatic string question();
        question = "";
        case ($urandom_range(0, 9))
            0:                                          // 乱来的一串
                for (int k = $urandom_range(0, 8); k > 0; k--) question = {question, pick("0123456789+-*/+-*/ x.a")};
            1:       question = {number(), gap(), "/", gap(), "0"};
            2:       question = {gap(), gap()};         // 空的，或者只有空白
            default: question = {gap(), number(), gap(), pick("+-*/"), gap(), number(), gap()};
        endcase
    endfunction

    // ── 标准答案：把一整串拿来读 ──
    task automatic read(input string s, input int from, output int k, output longint value);      // k：读到哪里
        k     = from;
        value = 0;
        while (k < s.len() && s[k] >= "0" && s[k] <= "9") begin
            if (value < 100000) value = value * 10 + longint'(s[k] - "0");                  // 够大就不再长
            k++;
        end
    endtask

    task automatic expect_job(input string s, input logic broken);
        string          t;
        int             p, q;
        longint         a, b;
        calc_pkg::job_t j;
        t = "";
        for (int k = 0; k < s.len(); k++)
            if (s[k] != " " && s[k] != 8'h0d && s[k] != 8'h0a) t = {t, s.substr(k, k)};
        if (t.len() == 0 && !broken) return;                        // 空的算式不出题
        j = '0;
        read(t, 0, p, a);
        q = p;
        b = 0;
        if (p < t.len()) read(t, p + 1, q, b);
        if (broken || p == 0 || p >= t.len() || q == p + 1 || q != t.len() ||
            (t[p] != "+" && t[p] != "-" && t[p] != "*" && t[p] != "/"))   j.status = calc_pkg::BAD_TEXT;
        else if (a > 65535 || b > 65535)                                  j.status = calc_pkg::TOO_BIG;
        else if (t[p] == "/" && b == 0)                                   j.status = calc_pkg::DIV_ZERO;
        else begin
            j.op = (t[p] == "+") ? calc_pkg::OP_ADD : (t[p] == "-") ? calc_pkg::OP_SUB : (t[p] == "*") ? calc_pkg::OP_MUL : calc_pkg::OP_DIV;
            j.a  = 16'(a);
            j.b  = 16'(b);
        end
        want[n_want] = j;
        said[n_want] = s;
        n_want++;
    endtask

    function automatic string show(input calc_pkg::job_t j);
        case (j.status)
            calc_pkg::OK:       show = $sformatf("%0d %s %0d", j.a, (j.op == calc_pkg::OP_ADD) ? "+" : (j.op == calc_pkg::OP_SUB) ? "-" : (j.op == calc_pkg::OP_MUL) ? "*" : "/", j.b);
            calc_pkg::BAD_TEXT: show = "BAD_TEXT";
            calc_pkg::TOO_BIG:  show = "TOO_BIG";
            calc_pkg::DIV_ZERO: show = "DIV_ZERO";
            default:            show = "x";
        endcase
    endfunction

    always @(posedge clk) begin
        if (!rst && out_valid === 1'b1 && out_ready) begin
            if (n_got >= n_want) begin
                $display("FAIL  m2：多交了一道题：%s", show(out_job));
                $fatal(1);
            end
            if (out_job.status !== want[n_got].status || (want[n_got].status == calc_pkg::OK && out_job !== want[n_got])) begin
                $display("  第 %0d 道题 \"%s=\"：应当是 %s，交出来的是 %s", n_got + 1, said[n_got], show(want[n_got]), show(out_job));
                $fatal(1, "FAIL  m2：前面 %0d 道都对", n_got);
            end
            n_got++;
        end
    end

    initial begin
        string s;
        logic  broken;
        int    hit;
        // 头几道是固定的，错了容易看
        for (int i = 0; i < N; i++) begin
            case (i)
                0:       s = "12*34";
                1:       s = "7-9";
                2:       s = "";
                3:       s = "65535+1";
                4:       s = "65536+1";
                5:       s = "8/0";
                6:       s = "5+";
                7:       s = "1+2+3";
                8:       s = " 1 0 / 2 ";
                default: s = question();
            endcase
            hit = (i > 8 && $urandom_range(0, 19) == 0) ? $urandom_range(0, s.len()) : -1;      // 第几个字符之前坏过一个字节
            broken = (hit >= 0);
            for (int k = 0; k < s.len(); k++) begin
                text[n_text] = {hit == k, s[k]};
                n_text++;
            end
            text[n_text] = {hit == s.len(), 8'("=")};
            n_text++;
            expect_job(s, broken);
        end
        repeat (3) @(negedge clk);
        rst = 1'b0;
        for (int t = 0; t < 400000 && (sent < n_text || n_got < n_want); t++) @(negedge clk);
        repeat (50) @(negedge clk);
        if (sent < n_text) $fatal(1, "FAIL  m2：%0d 个字符只收下 %0d 个，in_ready 一直是 0", n_text, sent);
        if (n_got < n_want) begin
            $display("  第 %0d 道题 \"%s=\" 没有交出来", n_got + 1, said[n_got]);
            $fatal(1, "FAIL  m2：应当有 %0d 道题，只交了 %0d 道", n_want, n_got);
        end
        if (bad_hs != 0) $fatal(1, "FAIL  m2：握手的规矩破了 %0d 次", bad_hs);
        $display("PASS  m2：%0d 个字符，%0d 道题全都读对了", n_text, n_got);
        $finish;
    end
endmodule

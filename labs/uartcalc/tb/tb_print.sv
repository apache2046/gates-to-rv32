// 里程碑 4 的验收：3000 个结果，核对写出来的每一行字。两头都随机停顿
`timescale 1ns/1ps
module tb_print;
    localparam int N = 3000;

    logic              clk = 1'b0, rst = 1'b1;
    logic              in_valid, in_ready, out_valid, out_ready = 1'b0;
    logic [15:0]       idx;
    calc_pkg::result_t in_result, results [N];
    logic [7:0]        out_char;
    int                sent, bad_hs, n_got = 0;
    string             line = "";

    rand_src #(.WIDTH(16)) u_src (.clk, .rst, .pct(70), .limit(N), .valid(in_valid), .ready(in_ready), .data(idx), .sent);
    assign in_result = in_valid ? results[idx] : 'x;

    print dut (.clk, .rst, .in_valid, .in_ready, .in_result, .out_valid, .out_ready, .out_char);

    hs_watch #(.NAME("out"), .WIDTH(8), .LIMIT(200)) u_watch (.clk, .rst, .valid(out_valid), .ready(out_ready), .data(out_char), .errors(bad_hs));

    always #5 clk = ~clk;
    always @(negedge clk) out_ready <= !rst && ($urandom_range(0, 9) < 6);

    function automatic string answer(input calc_pkg::result_t r);
        case (r.status)
            calc_pkg::OK:       if (r.neg) answer = $sformatf("-%0d", r.mag);
                                else       answer = $sformatf("%0d", r.mag);
            calc_pkg::BAD_TEXT: answer = "?";
            calc_pkg::TOO_BIG:  answer = "!";
            default:            answer = "/";
        endcase
    endfunction

    always @(posedge clk) begin
        if (!rst && out_valid === 1'b1 && out_ready) begin
            if (n_got >= N) $fatal(1, "FAIL  m4：全部写完之后又多出一个字符 %h", out_char);
            if (out_char === 8'h0a) begin
                if (line != answer(results[n_got])) begin
                    $display("  第 %0d 个结果应当写成 \"%s\"，写出来的是 \"%s\"", n_got + 1, answer(results[n_got]), line);
                    $fatal(1, "FAIL  m4：前面 %0d 个都对", n_got);
                end
                line = "";
                n_got++;
            end else begin
                line = $sformatf("%s%c", line, out_char);
                if (line.len() > 20) begin
                    $display("  第 %0d 个结果应当写成 \"%s\"，写了 \"%s\" 还没有换行", n_got + 1, answer(results[n_got]), line);
                    $fatal(1, "FAIL  m4：前面 %0d 个都对", n_got);
                end
            end
        end
    end

    initial begin
        for (int i = 0; i < N; i++) begin
            results[i].status = calc_pkg::OK;
            if (i > 9 && $urandom_range(0, 4) == 0) results[i].status = calc_pkg::status_t'($urandom_range(1, 3));
            results[i].mag    = $urandom >> $urandom_range(0, 31);          // 各种位数都要有
            results[i].neg    = (results[i].mag != 0 && results[i].mag < 65536) && ($urandom_range(0, 1) == 1);
            case (i)
                0: begin results[i].mag = 32'd408;         results[i].neg = 1'b0; end
                1: begin results[i].mag = 32'd0;           results[i].neg = 1'b0; end
                2: begin results[i].mag = 32'd10;          results[i].neg = 1'b0; end
                3: begin results[i].mag = 32'd6;           results[i].neg = 1'b1; end
                4: begin results[i].mag = 32'd65535;       results[i].neg = 1'b1; end
                5: begin results[i].mag = 32'd4294836225;  results[i].neg = 1'b0; end
                6: begin results[i].mag = 32'd1000000000;  results[i].neg = 1'b0; end
                7: results[i].status = calc_pkg::BAD_TEXT;
                8: results[i].status = calc_pkg::TOO_BIG;
                9: results[i].status = calc_pkg::DIV_ZERO;
                default: ;
            endcase
        end
        repeat (3) @(negedge clk);
        rst = 1'b0;
        for (int t = 0; t < N * 200 && n_got < N; t++) begin
            @(negedge clk);
            if (t == 2000 && n_got == 0) $fatal(1, "FAIL  m4：2000 个周期里一行也没有写出来，应当先写 \"408\"");
        end
        repeat (50) @(negedge clk);
        if (n_got < N) $fatal(1, "FAIL  m4：%0d 个结果只写出 %0d 行", N, n_got);
        if (bad_hs != 0) $fatal(1, "FAIL  m4：握手的规矩破了 %0d 次", bad_hs);
        $display("PASS  m4：%0d 行全部写对，从 1 位数到 10 位数，正的、负的、出错的都有", n_got);
        $finish;
    end
endmodule

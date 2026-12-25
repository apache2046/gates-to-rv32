`timescale 1ns/1ps
// 练习 fuse 的加试：同一对操作数，隔一会儿再来一次除法。中间可能什么也没有，可能夹着一条逐位的乘法
// （FAST = 0 的时候，乘法也要用 hi 和 lo），也可能夹着一条算到一半被 flush 的除法。
// 不管夹了什么，第二次的结果都要对。整套随机程序很难凑出这几种局面，所以在这里专门造。
module tb_fuse;
    logic        clk = 1'b0, rst = 1'b1;
    always #5 clk = ~clk;

    logic [2:0]  op = 3'd0;
    logic [31:0] a = 32'd0, b = 32'd0, result, unused;
    logic        start = 1'b0, take = 1'b0, kill = 1'b0, done;
    muldiv #(.FAST(1'b0)) dut (.clk, .rst, .op, .a, .b, .start, .take, .kill, .done, .result, .mul_go(1'b0), .mul_result(unused));

    string NAME [8] = '{"mul", "mulh", "mulhsu", "mulhu", "div", "divu", "rem", "remu"};
    string between = "什么也没有";

    function automatic logic [31:0] model(input logic [2:0] k, input logic [31:0] x, input logic [31:0] y);
        logic signed [63:0] sx, sy, ux, uy, p;
        sx = {{32{x[31]}}, x};
        sy = {{32{y[31]}}, y};
        ux = {32'd0, x};
        uy = {32'd0, y};
        case (k)
            3'd0, 3'd1: p = sx * sy;
            3'd2:       p = sx * uy;
            3'd3:       p = ux * uy;
            3'd4:       p = (y == 32'd0) ? -64'sd1 : sx / sy;
            3'd5:       p = (y == 32'd0) ? -64'sd1 : ux / uy;
            3'd6:       p = (y == 32'd0) ? sx : sx % sy;
            default:    p = (y == 32'd0) ? ux : ux % uy;
        endcase
        model = (k == 3'd1 || k == 3'd2 || k == 3'd3) ? p[63:32] : p[31:0];
    endfunction

    // 像 X 段那样用一次：start 举着，等 done，取走；kill_at 不是 0，就在第几个周期 flush 掉
    task automatic one(input logic [2:0] k, input logic [31:0] x, input logic [31:0] y, input int kill_at);
        int cycles;
        op = k; a = x; b = y;
        start = 1'b1;
        cycles = 1;
        #1;
        while (!done) begin
            if (cycles == kill_at) begin
                kill = 1'b1;
                @(negedge clk);
                kill  = 1'b0;
                start = 1'b0;
                return;
            end
            @(negedge clk);
            #1;
            cycles++;
            if (cycles > 60) begin
                $display("FAIL  %s %h, %h 等了 60 个周期还没有 done（前一条除法之后夹了：%s）", NAME[k], x, y, between);
                $fatal(1);
            end
        end
        if (result !== model(k, x, y)) begin
            $display("FAIL  %s %h, %h 得到 %h，应当是 %h（前一条除法之后夹了：%s）", NAME[k], x, y, result, model(k, x, y), between);
            $fatal(1);
        end
        take = 1'b1;
        @(negedge clk);
        take  = 1'b0;
        start = 1'b0;
    endtask

    function automatic logic [31:0] pick();
        case ($urandom % 4)
            0:       pick = {28'd0, 4'($urandom)};
            1:       pick = $urandom >> ($urandom % 32);
            2:       pick = ~($urandom >> ($urandom % 32));
            default: pick = $urandom;
        endcase
    endfunction

    logic [31:0] x, y;
    initial begin
        repeat (2) @(negedge clk);
        rst = 1'b0;
        for (int i = 0; i < 3000; i++) begin
            x = pick();
            y = pick();
            between = "什么也没有";
            one({1'b1, 2'($urandom)}, x, y, 0);
            case ($urandom % 5)
                0: ;
                1: begin between = "一条乘法";               one({1'b0, 2'($urandom)}, pick(), pick(), 0); end
                2: begin between = "同一对数的乘法";         one({1'b0, 2'($urandom)}, x, y, 0); end
                3: begin between = "一条被 flush 的除法";       one({1'b1, 2'($urandom)}, pick(), pick(), 1 + $urandom % 20); end
                4: begin between = "同一对数的、被 flush 的除法"; one({1'b1, 2'($urandom)}, x, y, 1 + $urandom % 20); end
            endcase
            one({1'b1, 2'($urandom)}, x, y, 0);
        end
        $display("PASS  fuse：同一对操作数隔一会儿再来，3000 次都对");
        $finish;
    end
endmodule

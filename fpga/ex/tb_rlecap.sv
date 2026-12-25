module tb_rlecap;
    logic        clk = 1'b0, rst = 1'b1, en = 1'b0, valid;
    logic [31:0] d = 32'd0, value, q [$], cur, was;   // cur：正在送的值；was：收的一方正在核对的样本
    logic [7:0]  count;
    int          items, best, run, n, total_in = 0, total_items = 0;
    rlecap dut (.*);
    always #5 clk = ~clk;

    // 收：每一项展开，和送进去的样本逐个对
    always @(negedge clk) if (!rst && valid) begin
        items++;
        if (count == 8'd0 || int'(count) > q.size()) begin
            $display("FAIL  送出 %0d 个 %h，可是只剩 %0d 个样本没有交代", count, value, q.size());
            $fatal(1);
        end
        for (int i = 0; i < int'(count); i++) begin
            was = q.pop_front();
            if (was !== value) begin
                $display("FAIL  这个样本是 %h，送出来的说是 %h", was, value);
                $fatal(1);
            end
        end
    end

    initial begin
        repeat (3) @(negedge clk);
        rst = 1'b0;
        for (int round = 0; round < 40; round++) begin
            items = 0; best = 0;
            repeat (1 + $urandom_range(30)) begin               // 一段一段地送，每段长短不一
                case ($urandom_range(3))
                    0:       run = 1;
                    1:       run = 1 + $urandom_range(5);
                    2:       run = 200 + $urandom_range(120);   // 会数满
                    default: run = 255;
                endcase
                cur = $urandom;
                best += (run + 254) / 255;
                for (int i = 0; i < run; i++) begin
                    #1;
                    en = 1'b1;
                    d  = cur;
                    q.push_back(cur);
                    total_in++;
                    @(negedge clk);
                end
            end
            #1 en = 1'b0;
            d = $urandom;
            repeat (9) @(negedge clk);
            #1;
            if (q.size() != 0) begin
                $display("FAIL  en 落下以后，还有 %0d 个样本没有送出来", q.size());
                $fatal(1);
            end
            if (items > best) begin
                $display("FAIL  功能对，但是没有压缩：%0d 项就够，送了 %0d 项", best, items);
                $fatal(1);
            end
            total_items += items;
            repeat ($urandom_range(5)) @(negedge clk);
            // 有时候记到一半就复位：手里没有送完的那一项作废，复位以后不许再冒出来
            if (round % 3 == 2) begin
                cur = $urandom;
                repeat (3) begin
                    #1;
                    en = 1'b1;
                    d  = cur;
                    q.push_back(cur);
                    @(negedge clk);
                end
                #1 rst = 1'b1;
                q.delete();
                repeat (2) @(negedge clk);
                #1 rst = 1'b0;
                en = 1'b0;
                repeat (6) @(negedge clk);
            end
        end
        $display("PASS  %0d 个样本压成 %0d 项，展开以后一个不差", total_in, total_items);
        $finish;
    end
endmodule

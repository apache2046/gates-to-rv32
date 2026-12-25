// onehot 的测试台：转过去试 16 种输入，转回来试 256 种
`timescale 1ns/1ps
module tb_onehot;
    logic       en, valid, want_v;
    logic [2:0] bin, bin_out, want_b;
    logic [7:0] hot, hot_in;
    int         bad = 0;

    onehot dut (.en(en), .bin(bin), .hot(hot), .hot_in(hot_in), .bin_out(bin_out), .valid(valid));

    initial begin
        hot_in = 8'd0;
        for (int i = 0; i < 16; i++) begin
            {en, bin} = i[3:0];
            #10;
            if (hot !== (en ? 8'd1 << bin : 8'd0)) begin
                if (bad < 3) $display("  en=%b bin=%0d：hot=%b", en, bin, hot);
                bad++;
            end
        end
        for (int v = 0; v < 256; v++) begin
            hot_in = v[7:0];
            want_v = ($countones(hot_in) == 1);
            want_b = 3'd0;
            for (int i = 0; i < 8; i++)
                if (want_v && hot_in[i]) want_b = 3'(i);
            #10;
            if (valid !== want_v || bin_out !== want_b) begin
                if (bad < 6)
                    $display("  hot_in=%b：valid=%b bin_out=%0d，应当是 valid=%b bin_out=%0d",
                             hot_in, valid, bin_out, want_v, want_b);
                bad++;
            end
        end
        if (bad != 0) begin
            $display("FAIL  onehot：272 种输入里有 %0d 种不对", bad);
            $fatal(1);
        end
        $display("PASS  onehot：两个方向都对，不是独热码的输入也认出来了");
        $finish;
    end
endmodule

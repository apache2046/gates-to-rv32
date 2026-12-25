// 电脑那一头的串口，只有仿真用。它*按自己的时钟走*，不看芯片的时钟：两头的波特率差多少，就真的差多少。
//   +image=文件    照 soc/sw/upload.py 的做法装程序：一直敲门，看见 serial 和问号以后，把映像送过去
//   +expect=文件   装好以后（没有映像就从头开始）收到的字要和它一个不差，对完了 done = 1
//   +skew=N        这一头的波特率故意快 N%
`timescale 1ns/1ps
module pc #(
    parameter int BAUD = 115_200
) (
    input  logic rx,
    output logic tx,
    output logic done
);
    real        t;                                          // 一位多少纳秒
    int         skew, file, b, n = 0, boots = 0;
    string      image, name, want = "", got = "", tail = "", s;
    logic       asked = 1'b0, listening = 1'b0;
    logic [7:0] c;

    task automatic send(input logic [7:0] x);
        tx = 1'b0;
        #(t);
        for (int i = 0; i < 8; i++) begin
            tx = x[i];
            #(t);
        end
        tx = 1'b1;
        #(t);
    endtask

    initial begin
        tx   = 1'b1;
        done = 1'b0;
        if (!$value$plusargs("skew=%d", skew)) skew = 0;
        t = 1.0e9 / (BAUD * (1.0 + skew / 100.0));
        if (!$value$plusargs("expect=%s", name)) name = "";
        file = $fopen(name, "r");
        if (file == 0) $fatal(1, "FAIL  pc：打不开 %s", name);
        for (b = $fgetc(file); b >= 0; b = $fgetc(file)) want = {want, $sformatf("%c", b)};
        $fclose(file);
        if ($value$plusargs("image=%s", image)) begin
            want = {"ok\n", want};
            while (!asked) begin
                send(8'h55);                                // 字母 U
                #2_000_000;
            end
            file = $fopen(image, "rb");
            if (file == 0) $fatal(1, "FAIL  pc：打不开 %s", image);
            listening = 1'b1;
            for (b = $fgetc(file); b >= 0; b = $fgetc(file)) begin
                send(8'(b));
                n++;
            end
            $write("\n[送出 %0d 个字节]\n", n);
        end else begin
            listening = 1'b1;
        end
    end

    function automatic logic ends(input string all, input string what);
        return all.len() >= what.len() && all.substr(all.len() - what.len(), all.len() - 1) == what;
    endfunction

    // 收：看见起始位，等一位半，在每一位的中间看一眼。最后应当看见停止位，没有看见，这个字就不可信
    always begin
        @(negedge rx);
        #(1.5 * t);
        for (int i = 0; i < 8; i++) begin
            c[i] = rx;
            #(t);
        end
        if (rx && (c == 8'h0a || (c >= 8'h20 && c < 8'h7f))) $write("%c", c);
        else if (c != 8'h0d)                                 $write("<%02x>", c);
        if (c != 8'h0d && c != 8'h00) begin
            s   = rx ? $sformatf("%c", c) : "\007";
            got = {got, s};
            if (ends(got, "boot: "))     boots++;
            if (ends(got, "serial\n?")) asked = 1'b1;
            if (listening && !done) begin
                tail = {tail, s};
                if (tail != want.substr(0, tail.len() - 1)) begin $display("\nFAIL  pc：第 %0d 个字不对", tail.len()); $fatal(1); end
                if (tail.len() == want.len()) done = 1'b1;
            end
        end
    end
endmodule

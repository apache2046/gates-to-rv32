// semaphore：一把钥匙。两个线程共用一条总线，拿到钥匙的才能说话。
//   make step-semaphore                用钥匙
//   make step-semaphore PLUS=+nokey    不用：两边的字节混在一起
`timescale 1ns/1ns
module tb;
    semaphore key = new(1);                              // 一把钥匙；new(2) 就是两把，同时能进两个
    string    bus = "";                                  // 总线上先后出现的字符
    bit       use_key;

    task automatic send(input string word);
        if (use_key) key.get(1);                         // 没有钥匙就在这里等
        for (int i = 0; i < word.len(); i++)
            #1 bus = {bus, word.substr(i, i)};
        if (use_key) key.put(1);                         // 用完一定要还，否则后面的人永远等下去
    endtask

    initial begin
        use_key = $test$plusargs("nokey") == 0;
        fork
            send("AAAA");
            send("bbbb");
        join
        $display("总线上依次出现：%s（%0d ns）", bus, $time);
        if (bus != "AAAAbbbb") $fatal(1, "FAIL  semaphore：两个人的话混在一起了");
        $display("PASS  semaphore");
        $finish;
    end
endmodule

// 第九步：mailbox。一个线程放，一个线程取，快的自动等慢的。
//   make step-mailbox               正确的写法
//   make step-mailbox PLUS=+oops    少写一个 automatic：放进去的全是同一个对象
`timescale 1ns/1ns
module tb;
    class txn;
        int id;
        function new(int id); this.id = id; endfunction
    endclass

    mailbox #(txn) box = new(2);                         // 最多放两件
    event          all_done;
    int            order [$];

    initial begin : producer
        for (int i = 0; i < 5; i++) begin
            automatic txn t    = new(i);                 // 每一圈都新造一个
            static    txn once = new(i);                 // 整个仿真只执行一次！不写 automatic 就是这个意思
            box.put($test$plusargs("oops") != 0 ? once : t);         // 满了就在这里等
            $display("%3d ns  放进第 %0d 件", $time, i);
        end
    end

    initial begin : consumer
        txn t;
        repeat (5) begin
            #10 box.get(t);                              // 空了就在这里等
            $display("%3d ns       取出 %0d", $time, t.id);
            order.push_back(t.id);
        end
        -> all_done;
    end

    initial begin
        @(all_done);
        foreach (order[i]) if (order[i] != i) $fatal(1, "FAIL  mailbox：取出来的次序不对");
        $display("PASS  mailbox");
        $finish;
    end
endmodule

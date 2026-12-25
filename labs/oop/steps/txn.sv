// 把“一笔 transaction”写成一个 class：一包数据，加上几个会用到它的函数。
module tb;
    class txn;
        bit [7:0] data;
        int       gap;

        function new(bit [7:0] data, int gap = 0);       // 构造函数：new 的时候执行
            this.data = data;                            // this.data 是成员，data 是参数
            this.gap  = gap;
        endfunction

        function string str();
            return $sformatf("先空 %0d 个周期，再送 %h", gap, data);
        endfunction
    endclass

    txn a, b;

    initial begin
        if (a == null) $display("刚声明时，a 里什么都没有：null");
        a = new(8'h5A, 3);
        b = new(8'hC3);
        $display("a：%s", a.str());
        $display("b：%s", b.str());
        b.gap = a.gap + 1;
        $display("b：%s", b.str());
        $display("PASS  txn");
        $finish;
    end
endmodule

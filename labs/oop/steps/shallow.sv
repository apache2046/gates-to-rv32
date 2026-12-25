// new p 只拷一层：里面的 handle 原样照抄，它指着的那个对象并没有多出来一个。
module tb;
    class header;
        bit [7:0] len = 8'd4;
    endclass

    class packet;
        header hd = new;                                 // 对象里装着另一个对象的 handle

        function packet copy();                          // 自己写的拷贝：里面那个也造一份新的
            copy    = new this;
            copy.hd = new hd;
        endfunction
    endclass

    packet p, q;

    initial begin
        p = new;
        q = new p;
        q.hd.len = 8'd9;
        $display("q = new p     改了 q 的 len，p 的 len 成了 %0d", p.hd.len);
        if (p.hd.len != 8'd9) $fatal(1, "FAIL  shallow");
        p = new;
        q = p.copy();
        q.hd.len = 8'd9;
        $display("q = p.copy()  改了 q 的 len，p 的 len 还是 %0d", p.hd.len);
        if (p.hd.len != 8'd4) $fatal(1, "FAIL  shallow");
        $display("PASS  shallow");
        $finish;
    end
endmodule

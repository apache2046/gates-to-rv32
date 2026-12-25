// @title class：成员、方法、构造函数 new、handle
module tb;
    `include "check.svh"
    class account;
        int balance;
        function new(int start = 0);
            balance = start;
        endfunction
        function void add(int balance);              // 参数和成员同名：用 this 区分
            this.balance += balance;
        endfunction
    endclass
    account a, b;
    initial begin
        `CHECK((a == null), 1'b1)
        a = new (100);
        b = a;                                       // 复制的是handle：两个名字指着同一个对象
        b.add(5);
        `CHECK(a.balance, 105)
        b = new ();
        b.add(1);
        `CHECK(a.balance, 105) `CHECK(b.balance, 1)
        `DONE
    end
endmodule

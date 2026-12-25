// @title typedef class：两个类互相提到对方；链表
module tb;
    `include "check.svh"
    typedef class node;
    class list;
        node head;
        extern function void add(int v);
        extern function int  sum();
    endclass
    class node;
        int  v;
        node next;
        list owner;
    endclass
    function void list::add(int v);
        node n = new;
        n.v     = v;
        n.next  = head;
        n.owner = this;
        head    = n;
    endfunction
    function int list::sum();
        node p = head;
        sum = 0;
        while (p != null) begin
            sum += p.v;
            p = p.next;
        end
    endfunction
    list l;
    initial begin
        l = new;
        l.add(1); l.add(20); l.add(300);
        `CHECK(l.sum(), 321) `CHECK(l.head.v, 300)
        `CHECK((l.head.owner == l), 1'b1)
        `DONE
    end
endmodule

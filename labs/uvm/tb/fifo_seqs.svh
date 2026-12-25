// sequence：决定送什么。它不是组件，不在树上；用的时候造一个，在某个 sequencer 上跑完就没了。

// 随机流量：每过一段换一个场景。scene 就是上一章那个类，原样拿来用
class traffic_seq extends uvm_sequence #(fifo_item);
    `uvm_object_utils(traffic_seq)
    int   n = 1000;
    scene sc;

    function new(string name = "traffic_seq");
        super.new(name);
        sc = new;
    endfunction

    virtual task body();
        int left = 0;
        repeat (n) begin
            if (left == 0) begin
                if (sc.randomize() == 0) `uvm_fatal("SEQ", "场景的约束没有解")
                left = sc.len;
            end
            left--;
            req = fifo_item::type_id::create("req");             // 向 factory 要：测试可以换成 corner_item
            start_item(req);
            req.max_gap = sc.max_gap;
            void'(req.randomize());
            finish_item(req);
        end
    endtask
endclass

// 固定快慢的一段
class paced_seq extends uvm_sequence #(fifo_item);
    `uvm_object_utils(paced_seq)
    int       n;
    bit [4:0] max_gap;

    function new(string name = "paced_seq");
        super.new(name);
    endfunction

    virtual task body();
        repeat (n) begin
            req = fifo_item::type_id::create("req");
            start_item(req);
            req.max_gap = max_gap;
            void'(req.randomize());
            finish_item(req);
        end
    endtask
endclass

// 虚拟 sequence：自己不产生 transaction，只安排两侧各跑什么、什么时候一起跑
class traffic_vseq extends uvm_sequence;
    `uvm_object_utils(traffic_vseq)
    int                        n = 1000;
    uvm_sequencer #(fifo_item) in_sqr, out_sqr;

    function new(string name = "traffic_vseq");
        super.new(name);
    endfunction

    virtual task body();
        traffic_seq a = traffic_seq::type_id::create("a");
        traffic_seq b = traffic_seq::type_id::create("b");
        a.n = n;
        b.n = n;
        fork
            a.start(in_sqr, this);
            b.start(out_sqr, this);
        join
    endtask
endclass

// 两侧配合着来：写得快、读得慢（装满），再反过来（放空）。单独看哪一侧都做不到这件事
class pressure_vseq extends traffic_vseq;
    `uvm_object_utils(pressure_vseq)

    function new(string name = "pressure_vseq");
        super.new(name);
    endfunction

    task round(int len, bit [4:0] in_gap, bit [4:0] out_gap);
        paced_seq a = paced_seq::type_id::create("a");
        paced_seq b = paced_seq::type_id::create("b");
        a.n = len;  a.max_gap = in_gap;
        b.n = len;  b.max_gap = out_gap;
        fork
            a.start(in_sqr, this);
            b.start(out_sqr, this);
        join
    endtask

    virtual task body();
        for (int left = n, k = 0; left > 0; k++) begin
            int len = (left < 20) ? left : 20;
            case (k % 4)
                0: round(len, 5'd0, 5'd20);
                1: round(len, 5'd20, 5'd0);
                2: round(len, 5'd6, 5'd6);
                3: round(len, 5'd1, 5'd1);
            endcase
            left -= len;
        end
    endtask
endclass

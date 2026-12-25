// 一笔 transaction。和上一章的 txn 比，只多了两样：继承 uvm_sequence_item，登记到 factory。
class fifo_item extends uvm_sequence_item;
    `uvm_object_utils(fifo_item)
    rand bit [7:0] data;
    rand bit [7:0] dice;                         // 掷一次骰子，gap 由它换算出来
    bit [4:0]      gap;                          // 开始之前先空几个周期
    bit [4:0]      max_gap = 3;

    function new(string name = "fifo_item");
        super.new(name);
    endfunction

    function void post_randomize();
        gap = 5'(int'(dice) % (int'(max_gap) + 1));
        shape();
    endfunction

    virtual function void shape();               // 留给子类
    endfunction

    virtual function string convert2string();    // 打印的时候用，UVM 约定叫这个名字
        return $sformatf("先空 %0d 个周期，再送 %h", gap, data);
    endfunction
endclass

class corner_item extends fifo_item;             // 四分之三是全 0 或全 1
    `uvm_object_utils(corner_item)
    function new(string name = "corner_item");
        super.new(name);
    endfunction
    virtual function void shape();
        if (dice[7:6] != 2'b00) data = dice[5] ? 8'hFF : 8'h00;
    endfunction
endclass

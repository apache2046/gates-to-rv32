// 一笔 transaction：送一个字节，送之前先空 gap 个周期。取数据的那一侧也用它，只看 gap。
class txn;
    rand bit [7:0] data;
    rand bit [7:0] dice;                         // 掷一次骰子，gap 由它换算出来
    bit [4:0]      gap;
    bit [4:0]      max_gap = 3;                  // 旋钮：最多空几个周期

    // 每一笔都要做的随机不写成约束：没有约束就不用请求解器，快几千倍（make cost 量得到）
    function void post_randomize();
        gap = 5'(int'(dice) % (int'(max_gap) + 1));
        shape();
    endfunction

    virtual function void shape();               // 留给子类：还想怎么改
    endfunction

    virtual function txn copy();
        copy = new this;
    endfunction

    virtual function string str();
        return $sformatf("先空 %0d 个周期，再送 %h", gap, data);
    endfunction
endclass

// 会说话的：每产生一笔就打印出来
class talk_txn extends txn;
    virtual function void shape();
        $display("  %s", str());
    endfunction
endclass

// 专挑边角的数据：四分之三是全 0 或全 1
class corner_txn extends txn;
    virtual function void shape();
        if (dice[7:6] != 2'b00) data = dice[5] ? 8'hFF : 8'h00;
    endfunction

    virtual function txn copy();
        corner_txn c = new this;
        return c;
    endfunction
endclass

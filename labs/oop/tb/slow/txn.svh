// 同样一笔 transaction，但是间隔和数据都写成约束：每一笔都要请求解器算一次。
class txn;
    rand bit [7:0] data;
    rand bit [4:0] gap;
    bit [4:0]      max_gap = 3;

    constraint c_gap { gap <= max_gap; }

    virtual function txn copy();
        copy = new this;
    endfunction
endclass

class corner_txn extends txn;
    constraint c_data { data dist {8'h00 := 3, 8'hFF := 3, [8'h01:8'hFE] :/ 2}; }

    virtual function txn copy();
        corner_txn c = new this;
        return c;
    endfunction
endclass

// 参考模型。不照着 RTL 一个周期一个周期地数，而是记住“第几个时钟沿上会数到头”，要用的时候再算。
class tmr_model;
    bit        en, loop, ie, done;
    bit [15:0] load = 16'h00FF;
    bit [15:0] stopped;                          // 没在走的时候，COUNT 停在几
    longint    zero_at;                          // 在走的时候：第几个沿上发现 COUNT 已经是 0

    // 把第 t 个沿以及之前该发生的事都算上
    function void advance(longint t);
        while (en && zero_at <= t) begin
            done = 1'b1;
            if (loop) zero_at += longint'(load) + 1;             // 重新装入，再走 load + 1 个周期
            else begin
                en      = 1'b0;
                stopped = 16'd0;
            end
        end
    endfunction

    function bit [15:0] count_after(longint t);  // 第 t 个沿之后的 COUNT
        return en ? 16'(zero_at - t - 1) : stopped;
    endfunction

    // 第 t 个沿上读：看到的是这个沿之前的状态
    function bit [31:0] read(longint t, bit [4:0] addr);
        advance(t - 1);
        case (addr[4:2])
            3'd0:    return {29'd0, ie, loop, en};
            3'd1:    return {16'd0, load};
            3'd2:    return {16'd0, count_after(t - 1)};
            3'd3:    return {31'd0, done};
            3'd4:    return 32'h544D_5201;
            default: return 32'd0;
        endcase
    endfunction

    // 第 t 个沿上写：这个沿上计数照常进行，然后软件写的值盖上去
    function void write(longint t, bit [4:0] addr, bit [31:0] data);
        bit was_en, hit;
        advance(t - 1);
        was_en = en;
        hit    = en && zero_at == t;
        advance(t);
        case (addr[4:2])
            3'd0: begin
                if (data[0]) begin
                    if (!was_en) zero_at = t + longint'(load) + 1;               // 0 → 1：装入，开始走
                    else if (!en) zero_at = t + 1;                               // 刚好这一沿停下，又写 1：接着走
                end else if (en) stopped = count_after(t);                       // 停下，COUNT 留在原处
                en   = data[0];
                loop = data[1];
                ie   = data[2];
            end
            3'd1: load = data[15:0];
            3'd3: if (data[0] && !hit) done = 1'b0;                              // 同一沿上又置又清：置 1 优先
            default: ;
        endcase
    endfunction
endclass

class tmr_scoreboard extends uvm_subscriber #(bus_item);
    `uvm_component_utils(tmr_scoreboard)
    tmr_model m;
    int       checked = 0;

    function new(string name, uvm_component parent);
        super.new(name, parent);
        m = new;
    endfunction

    virtual function void write(bus_item t);
        bit [31:0] want;
        want = m.read(t.cycle, t.addr);          // 读和写都先问一次：顺便得到这一沿之前的 done 和 ie
        if (t.irq != (m.done && m.ie))
            `uvm_error("SB", $sformatf("第 %0d 个周期 irq = %b，应为 %b", t.cycle, t.irq, m.done && m.ie))
        if (t.write) m.write(t.cycle, t.addr, t.data);
        else begin
            checked++;
            if (t.data != want) `uvm_error("SB", $sformatf("第 %0d 个周期%s，应为 %h", t.cycle, t.convert2string(), want))
        end
    endfunction

    virtual function void check_phase(uvm_phase phase);
        if (checked == 0 && $test$plusargs("nosb") == 0) `uvm_error("SB", "一次读都没有检查过")
    endfunction
endclass

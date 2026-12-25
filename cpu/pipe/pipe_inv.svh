    // 流水线内部的不变量：不管取进来什么指令、跑了多久，每个周期都成立（make inv 用归纳法证明）。
    // 这几行会被插到处理器副本的 endmodule 前面，所以能直接用里面的信号；core_pipe.sv 本身不动。
    logic started = 1'b0, stalled = 1'b0;
    always_ff @(posedge clk) begin
        started <= 1'b1;
        stalled <= !rst && stall;              // 上一个周期是不是在 stall
    end
    always_comb if (!started) assume (rst);    // 从复位开始

    always_comb if (started) begin
        // bubble 真的什么也不会做：控制信号全是 0
        i_bubble_ex:  assert (id_ex.valid  || id_ex.ctrl  == '0);
        i_bubble_mem: assert (ex_mem.valid || ex_mem.ctrl == '0);
        i_bubble_wb:  assert (mem_wb.valid || mem_wb.ctrl == '0);
        // stall 和 flush 不会同时发生；stall 不会连着两个周期
        i_exclusive:  assert (!(stall && kill));
        i_once:       assert (!(stall && stalled));
        // 正在取的，是 ID 那条的下一个地址；ID 那条，又是 EX 那条的下一个地址
        i_pc:         assert (!if_id.valid || pc == if_id.pc + 32'd4);
        i_order:      assert (!(if_id.valid && id_ex.valid) || if_id.pc == id_ex.pc + 32'd4);
        // EX 那条，正是 MEM 那条算出来的下一条
        i_next:       assert (!(id_ex.valid && ex_mem.valid) || id_ex.pc == ex_mem.ret.next_pc);
    end

// 随机程序测试。每段程序是 16 个随机字节，处理器执行一条，下面的模型也做一条，然后比较全部状态。
//   +lit=2    只出已经点亮的指令：1 = set，2 再加 add，3 再加 out，4 = 全部（默认）
`timescale 1ns/1ps
module tb_tinycpu;
    logic       clk = 1'b0, rst;
    logic [3:0] pc;
    logic [7:0] insn;
    logic       out_valid;
    logic [7:0] out_data;
    logic [7:0] rom [16];

    // 模型的状态：和处理器一样，PC、四个寄存器，外加这一条送出了什么
    logic [3:0] m_pc;
    logic [7:0] m_r [4];
    logic       m_valid;
    logic [7:0] m_data;
    logic       m_sent;                     // 复位以来送出过没有：送出过，out_data 就要一直保持到下一次 out
    int         lit = 4, jumps = 0, stays = 0;

    tinycpu dut (.*);
    assign insn = rom[pc];                  // 程序 ROM：异步读，给出 pc 当拍就有指令
    always #5 clk = ~clk;

    // 标准答案：照着指令表，一条指令一个分支
    task automatic model_step(input logic [7:0] i);
        logic [7:0] b;
        b = m_r[i[1:0]];
        m_pc = m_pc + 4'd1;
        m_valid = 1'b0;
        case (i[7:6])
            2'b00: m_r[i[5:4]] = 8'(i[3:0]);
            2'b01: m_r[i[5:4]] = m_r[i[3:2]] + b;
            2'b10: begin m_valid = 1'b1; m_data = b; m_sent = 1'b1; end
            2'b11: if (b != m_r[0]) begin m_pc = i[5:2]; jumps++; end else stays++;
        endcase
    endtask

    function automatic string dis(input logic [7:0] i);
        case (i[7:6])
            2'b00:   dis = $sformatf("set r%0d, %0d", i[5:4], i[3:0]);
            2'b01:   dis = $sformatf("add r%0d, r%0d, r%0d", i[5:4], i[3:2], i[1:0]);
            2'b10:   dis = $sformatf("out r%0d", i[1:0]);
            default: dis = $sformatf("jne r%0d, %0d", i[1:0], i[5:2]);
        endcase
    endfunction

    task automatic compare(input int p, input int n, input string what);
        bit ok;
        ok = pc === m_pc && out_valid === m_valid && (!m_sent || out_data === m_data);
        for (int k = 0; k < 4; k++) ok &= dut.r[k] === m_r[k];
        if (ok) return;
        $display("第 %0d 段程序，第 %0d 条 %s 之后：", p, n, what);
        if (pc !== m_pc) $display("  PC 是 %0d，应当是 %0d", pc, m_pc);
        for (int k = 0; k < 4; k++) if (dut.r[k] !== m_r[k]) $display("  r%0d 是 %0d，应当是 %0d", k, dut.r[k], m_r[k]);
        if (out_valid !== m_valid) $display("  out_valid 是 %b，应当是 %b", out_valid, m_valid);
        else if (m_valid && out_data !== m_data) $display("  送出的是 %0d，应当是 %0d", out_data, m_data);
        else if (m_sent && out_data !== m_data) $display("  out_data 是 %0d，没有保持住上次送出的 %0d", out_data, m_data);
        $fatal(1, "tinycpu 和指令表对不上");
    endtask

    initial begin
        void'($value$plusargs("lit=%d", lit));
        for (int p = 1; p <= 500; p++) begin
            rst = 1'b1;
            for (int k = 0; k < 16; k++) rom[k] = {2'($urandom % lit), 6'($urandom)};
            repeat (2) @(negedge clk);
            // 寄存器里先放好随机数。有意让一半的寄存器和 r0 相同，不然 jne 几乎每次都跳
            m_r[0] = 8'($urandom);
            for (int k = 1; k < 4; k++) m_r[k] = ($urandom % 2 == 0) ? m_r[0] : 8'($urandom);
            for (int k = 0; k < 4; k++) dut.r[k] = m_r[k];
            m_pc = 4'd0;
            m_valid = 1'b0;
            m_sent = 1'b0;
            @(negedge clk);                             // 再复位一个周期：寄存器不许变，PC 停在 0
            compare(p, 0, "（还在复位）");
            rst = 1'b0;
            for (int n = 1; n <= 40; n++) begin
                logic [7:0] i;
                i = rom[m_pc];
                model_step(i);
                @(posedge clk);
                #1;
                compare(p, n, dis(i));
                @(negedge clk);
            end
        end
        if (lit < 4) $display("PASS  tinycpu：只用前 %0d 种指令，500 段随机程序，20000 条，全部和指令表一致", lit);
        else $display("PASS  tinycpu：500 段随机程序，20000 条，全部和指令表一致；jne 跳了 %0d 次，没有跳 %0d 次", jumps, stays);
        $finish;
    end
endmodule

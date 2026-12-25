// 练习 twostep 的测试。存储器是同步读的：时钟沿看一眼 addr，沿之后才给出指令。
// 每条指令正好两个周期：第二个沿之后，寄存器、输出、下一条的地址都要和指令表一致；第一个沿不许改寄存器
`timescale 1ns/1ps
module tb_twostep;
    logic       clk = 1'b0, rst;
    logic [3:0] addr;
    logic [7:0] insn;
    logic       out_valid;
    logic [7:0] out_data;
    logic [7:0] rom [16];
    logic [3:0] m_pc;
    logic [7:0] m_r [4];
    logic       m_valid;
    logic [7:0] m_data;

    twostep dut (.*);
    always_ff @(posedge clk) insn <= rom[addr];     // 程序存储器：同步读
    always #5 clk = ~clk;

    task automatic model_step(input logic [7:0] i);
        logic [7:0] b;
        b = m_r[i[1:0]];
        m_pc = m_pc + 4'd1;
        m_valid = 1'b0;
        case (i[7:6])
            2'b00: m_r[i[5:4]] = 8'(i[3:0]);
            2'b01: m_r[i[5:4]] = m_r[i[3:2]] + b;
            2'b10: begin m_valid = 1'b1; m_data = b; end
            2'b11: if (b != m_r[0]) m_pc = i[5:2];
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

    // 比较寄存器和 out_valid；when 说明现在是哪一刻
    task automatic compare(input int p, input int n, input string when_, input logic valid);
        for (int k = 0; k < 4; k++) if (dut.r[k] !== m_r[k])
            $fatal(1, "第 %0d 段程序，第 %0d 条，%s：r%0d 是 %0d，应当是 %0d", p, n, when_, k, dut.r[k], m_r[k]);
        if (out_valid !== valid)
            $fatal(1, "第 %0d 段程序，第 %0d 条，%s：out_valid 是 %b，应当是 %b", p, n, when_, out_valid, valid);
    endtask

    initial begin
        $dumpfile("build/twostep.vcd");
        $dumpvars(0, tb_twostep);
        for (int p = 1; p <= 300; p++) begin
            rst = 1'b1;
            for (int k = 0; k < 16; k++) rom[k] = 8'($urandom);
            if (p == 1) $readmemh("build/sum.hex", rom);        // 第一段是 1 加到 10，方便看波形
            repeat (2) @(negedge clk);
            m_r[0] = 8'($urandom);
            for (int k = 1; k < 4; k++) m_r[k] = ($urandom % 2 == 0) ? m_r[0] : 8'($urandom);
            for (int k = 0; k < 4; k++) dut.r[k] = m_r[k];
            m_pc = 4'd0;
            rst = 1'b0;
            for (int n = 1; n <= 40; n++) begin
                logic [7:0] i;
                i = rom[m_pc];
                #1;
                if (addr !== m_pc) $fatal(1, "第 %0d 段程序，取第 %0d 条：addr 是 %0d，应当是 %0d", p, n, addr, m_pc);
                @(posedge clk);
                #1;
                compare(p, n, {dis(i), " 刚刚取到"}, 1'b0);
                model_step(i);
                @(posedge clk);
                #1;
                compare(p, n, {dis(i), " 执行之后"}, m_valid);
                if (m_valid && out_data !== m_data) $fatal(1, "第 %0d 段程序，第 %0d 条 %s：送出 %0d，应当是 %0d", p, n, dis(i), out_data, m_data);
                @(negedge clk);
            end
        end
        $display("PASS  300 段随机程序，12000 条指令，每条正好两个周期，全部正确");
        $finish;
    end
endmodule

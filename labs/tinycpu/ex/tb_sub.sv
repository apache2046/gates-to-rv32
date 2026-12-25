// 练习 sub 的测试：随机程序里五种指令都有。原来的四条必须照旧，sub 必须是 rd = rd - rb
`timescale 1ns/1ps
module tb_sub;
    logic       clk = 1'b0, rst;
    logic [3:0] pc;
    logic [7:0] insn;
    logic       out_valid;
    logic [7:0] out_data;
    logic [7:0] rom [16];
    logic [3:0] m_pc;
    logic [7:0] m_r [4];
    logic       m_valid;
    logic [7:0] m_data;
    int         subs = 0;

    tinycpu dut (.*);
    assign insn = rom[pc];
    always #5 clk = ~clk;

    function automatic logic is_sub(input logic [7:0] i);
        is_sub = i[7:6] == 2'b10 && i[3:2] == 2'b01;
    endfunction

    task automatic model_step(input logic [7:0] i);
        logic [7:0] b;
        b = m_r[i[1:0]];
        m_pc = m_pc + 4'd1;
        m_valid = 1'b0;
        if (is_sub(i)) begin
            m_r[i[5:4]] = m_r[i[5:4]] - b;
            subs++;
        end else case (i[7:6])
            2'b00: m_r[i[5:4]] = 8'(i[3:0]);
            2'b01: m_r[i[5:4]] = m_r[i[3:2]] + b;
            2'b10: begin m_valid = 1'b1; m_data = b; end
            2'b11: if (b != m_r[0]) m_pc = i[5:2];
        endcase
    endtask

    function automatic string dis(input logic [7:0] i);
        if (is_sub(i)) dis = $sformatf("sub r%0d, r%0d", i[5:4], i[1:0]);
        else case (i[7:6])
            2'b00:   dis = $sformatf("set r%0d, %0d", i[5:4], i[3:0]);
            2'b01:   dis = $sformatf("add r%0d, r%0d, r%0d", i[5:4], i[3:2], i[1:0]);
            2'b10:   dis = $sformatf("out r%0d", i[1:0]);
            default: dis = $sformatf("jne r%0d, %0d", i[1:0], i[5:2]);
        endcase
    endfunction

    initial begin
        for (int p = 1; p <= 500; p++) begin
            rst = 1'b1;
            for (int k = 0; k < 16; k++) begin
                rom[k] = 8'($urandom);
                if (rom[k][7:6] == 2'b10) begin                 // op = 10 的编码里只有 out 和 sub 两种
                    if ($urandom % 3 == 0) rom[k][5:2] = 4'b0000;
                    else rom[k][3:2] = 2'b01;
                end
            end
            repeat (2) @(negedge clk);
            m_r[0] = 8'($urandom);
            for (int k = 1; k < 4; k++) m_r[k] = ($urandom % 2 == 0) ? m_r[0] : 8'($urandom);
            for (int k = 0; k < 4; k++) dut.r[k] = m_r[k];
            m_pc = 4'd0;
            rst = 1'b0;
            for (int n = 1; n <= 40; n++) begin
                logic [7:0] i;
                logic       bad;
                i = rom[m_pc];
                model_step(i);
                @(posedge clk);
                #1;
                bad = pc !== m_pc || out_valid !== m_valid || (m_valid && out_data !== m_data);
                for (int k = 0; k < 4; k++) bad |= dut.r[k] !== m_r[k];
                if (bad) begin
                    $display("第 %0d 段程序，第 %0d 条 %s 之后：", p, n, dis(i));
                    if (pc !== m_pc) $display("  PC 是 %0d，应当是 %0d", pc, m_pc);
                    for (int k = 0; k < 4; k++) if (dut.r[k] !== m_r[k]) $display("  r%0d 是 %0d，应当是 %0d", k, dut.r[k], m_r[k]);
                    if (out_valid !== m_valid) $display("  out_valid 是 %b，应当是 %b", out_valid, m_valid);
                    else if (m_valid && out_data !== m_data) $display("  送出的是 %0d，应当是 %0d", out_data, m_data);
                    $fatal(1, "处理器和指令表对不上");
                end
                @(negedge clk);
            end
        end
        $display("PASS  500 段随机程序，20000 条指令全部正确，其中 sub 有 %0d 条", subs);
        $finish;
    end
endmodule

// 练习 lsu 的测试台：八条访存指令 × 每个对齐的偏移 × 50 组随机数据。参考答案按“一个字节一个字节地搬”来算
`timescale 1ns/1ps
module tb_lsu;
    logic [1:0]  offset;
    logic [2:0]  funct3;
    logic        we;
    logic [31:0] store_data, wdata, rdata, load_data;
    logic [3:0]  wstrb;

    lsu dut (.*);

    int          size, n = 0;
    logic [31:0] want, mem_new, mem_want;
    string       name;

    function automatic string insn_name(input logic store, input logic [2:0] f3);
        case (f3)
            3'b000:  insn_name = store ? "sb" : "lb";
            3'b001:  insn_name = store ? "sh" : "lh";
            3'b010:  insn_name = store ? "sw" : "lw";
            3'b100:  insn_name = "lbu";
            default: insn_name = "lhu";
        endcase
    endfunction

    initial begin
        for (int f = 0; f < 6; f++) begin
            if (f == 3) continue;
            funct3 = 3'(f);
            size   = 1 << funct3[1:0];
            for (int o = 0; o < 4; o += size) begin
                offset = 2'(o);
                repeat (50) begin
                    // 取数
                    we = 1'b0; rdata = $urandom; store_data = $urandom;
                    #1;
                    want = 32'd0;
                    for (int i = 0; i < size; i++) want[8*i +: 8] = rdata[8*(o + i) +: 8];
                    if (!funct3[2]) for (int i = size; i < 4; i++) want[8*i +: 8] = {8{want[8*size - 1]}};
                    n++;
                    name = insn_name(1'b0, funct3);
                    if (load_data !== want)
                        $fatal(1, "FAIL  lsu：%s，偏移 %0d，存储器里的字是 %h：得到 %h，应当是 %h", name, o, rdata, load_data, want);
                    if (wstrb !== 4'b0000) $fatal(1, "FAIL  lsu：%s 是取数，wstrb 却是 %b，应当是 0000", name, wstrb);
                    // 存数（无符号的两种没有对应的存数指令）
                    if (!funct3[2]) begin
                        we = 1'b1;
                        #1;
                        mem_new  = rdata;
                        mem_want = rdata;
                        for (int i = 0; i < 4; i++) if (wstrb[i] === 1'b1) mem_new[8*i +: 8] = wdata[8*i +: 8];
                        for (int i = 0; i < size; i++) mem_want[8*(o + i) +: 8] = store_data[8*i +: 8];
                        n++;
                        name = insn_name(1'b1, funct3);
                        if (mem_new !== mem_want)
                            $fatal(1, "FAIL  lsu：%s，偏移 %0d，数据 %h，原来的字是 %h：写完变成 %h，应当是 %h（wstrb = %b）",
                                   name, o, store_data, rdata, mem_new, mem_want, wstrb);
                    end
                end
            end
        end
        $display("PASS  lsu：%0d 次读写全部正确", n);
        $finish(0);
    end
endmodule

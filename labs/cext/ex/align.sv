// 练习 align：这个对齐单元是对的，但是跳到一个字的后半时，总要白等一个周期。
// 如果那里正好是一条 16 位的指令，字一到手就可以交出去。改掉它，测试台会数周期。
module align (
    input  logic        clk,
    input  logic        rst,
    input  logic        jump,          // 从 target 重新开始，剩下的全部不要
    input  logic [31:0] target,
    // 上游：跳转之后从 target 所在的那个字起，按顺序一个一个来
    input  logic        in_valid,
    output logic        in_ready,
    input  logic [31:0] in_word,
    // 下游
    output logic        out_valid,
    input  logic        out_ready,
    output logic [31:0] out_insn,      // 16 位的指令放在低半，高半填 0
    output logic [31:0] out_pc
);
    logic        have;                 // save 里有上一个字剩下的高半
    logic [15:0] save;
    logic        skip;                 // 刚跳到一个字的后半：这个字的低半不要
    logic [31:0] pc;

    logic [15:0] lo;                   // 这条指令的低 16 位：它的最低两位说明它有多长
    logic        is32, only_save, go;
    assign lo        = have ? save : in_word[15:0];
    assign is32      = (lo[1:0] == 2'b11);
    assign only_save = have && !is32;  // 剩下的半个字自己就是一条指令，不用等新的字

    assign out_valid = !skip && (only_save || in_valid);
    assign out_insn  = !is32 ? {16'd0, lo} : have ? {in_word[15:0], save} : in_word;
    assign out_pc    = pc;
    assign go        = out_valid && out_ready;
    assign in_ready  = skip || (go && !only_save);

    always_ff @(posedge clk) begin
        if (rst || jump) begin
            have <= 1'b0;
            skip <= jump && target[1];
            pc   <= jump ? target : 32'd0;
        end else if (skip) begin
            if (in_valid) begin        // 低半丢掉，高半先存起来
                save <= in_word[31:16];
                have <= 1'b1;
                skip <= 1'b0;
            end
        end else if (go) begin
            pc   <= pc + (is32 ? 32'd4 : 32'd2);
            save <= in_word[31:16];
            // 用掉的是整整一个字，或者正好把剩下的半个用完：手里不剩东西
            have <= !(only_save || (!have && is32));
        end
    end
endmodule

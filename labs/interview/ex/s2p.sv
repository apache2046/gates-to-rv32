// 练习 s2p：串转并。一位一位来的数据，收满 W 位就交出一个字
//   1. bit_valid 为 1 的周期，bit_in 是有效的一位；中间可以有空闲的周期。
//   2. 高位先到：每个字的第一位放在最高位。
//   3. 收到一个字的最后一位之后，下一个周期 word_valid 为 1，只高一个周期。
//   4. word 从 word_valid 为 1 的那个周期起保持不变，直到下一个字收满。
//   5. 位可以不停地来，两个字之间没有间隙。W 不一定是 2 的幂。
//   6. 复位会丢掉收到一半的字。
module s2p #(
    parameter int W = 8                  // 一个字几位，不小于 2
) (
    input  logic         clk,
    input  logic         rst,
    input  logic         bit_valid,
    input  logic         bit_in,
    output logic         word_valid,
    output logic [W-1:0] word
);
    // 删掉下面两行，写你自己的
    assign word_valid = 1'b0;
    assign word       = '0;
endmodule

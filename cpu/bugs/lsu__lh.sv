// 错误 1：lh 的符号扩展看错了位（看的是第 7 位而不是第 15 位）
// （由 lsu.sv 改一处得到：3'b001: load_data = {{16{shifted[15]}}, shifted[15:0]}; // lh  →  3'b001: load_data = {{16{shifted[7]}}, shifted[15:0]}; // lh）
// 访存对齐（load / store unit）：存储器一次读写一个 32 位的字，
// 而指令可能只要其中的 1 个或 2 个字节。这个模块负责“挑出来”和“放进去”。纯组合逻辑。
module lsu (
    input  logic [1:0]  offset,        // 地址的低两位：要的字节在这个字里的位置
    input  logic [2:0]  funct3,        // 宽度与符号：000 字节，001 半字，010 字；最高位为 1 表示无符号
    // 存数
    input  logic        we,
    input  logic [31:0] store_data,    // rs2 的值
    output logic [3:0]  wstrb,         // 写这个字里的哪几个字节
    output logic [31:0] wdata,
    // 取数
    input  logic [31:0] rdata,         // 存储器给出的整个字
    output logic [31:0] load_data      // 扩展到 32 位之后的结果
);
    // ── 存数：把数据复制到每条字节通道上，再用 wstrb 指定真正要写的通道 ──
    logic [3:0] mask;
    always_comb begin
        case (funct3[1:0])
            2'b00:   begin wdata = {4{store_data[7:0]}};  mask = 4'b0001; end
            2'b01:   begin wdata = {2{store_data[15:0]}}; mask = 4'b0011; end
            default: begin wdata = store_data;            mask = 4'b1111; end
        endcase
    end
    assign wstrb = we ? (mask << offset) : 4'b0000;

    // ── 取数：先把要的字节移到最低位，再按宽度截取、扩展 ──
    logic [31:0] shifted;
    assign shifted = rdata >> {offset, 3'b000};          // 右移 0、8、16 或 24 位

    always_comb begin
        case (funct3)
            3'b000:  load_data = {{24{shifted[7]}},  shifted[7:0]};     // lb
            3'b001:  load_data = {{16{shifted[7]}},  shifted[15:0]};    // lh
            3'b100:  load_data = {24'b0, shifted[7:0]};                 // lbu
            3'b101:  load_data = {16'b0, shifted[15:0]};                // lhu
            default: load_data = shifted;                               // lw
        endcase
    end
endmodule

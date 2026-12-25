// custom_test.h —— tb/custom_test.sv 在 ISS 里的样子（写法见 custom_model.h）
#pragma once
#include <cstdint>
#include <vector>

struct CustomModel {
    uint32_t acc = 0;                                                    // 累加器
    bool operator()(uint32_t insn, uint32_t rs1, uint32_t rs2, uint32_t& rd) {
        const uint32_t funct3 = insn >> 12 & 7, funct7 = insn >> 25;
        if ((insn & 0x7f) != 0x0b || funct3 > 2 || funct7 != 0) return false;
        if (funct3 == 0) rd = rs1 + rs2;
        else if (funct3 == 1) rd = acc += rs1 * (rs2 & 0xff);
        else rd = acc, acc = rs1;
        return true;
    }
    static std::vector<uint32_t> encodings() { return {0, 1 << 12, 1 << 12, 2 << 12}; }
};

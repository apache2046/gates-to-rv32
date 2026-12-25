// custom_model.h —— 自定义指令在 ISS 里的样子，和 rtl/custom_unit.sv 一一对应：改一边就要改另一边。
//
// ISS 每执行一条 custom-0 指令恰好调用它一次，所以它可以有自己的状态（这里是累加器），
// 写成成员变量就行；每个程序开始时都是一份新的，相当于复位。
#pragma once
#include <cstdint>
#include <vector>

struct CustomModel {
    uint32_t acc = 0;

    static uint32_t dot4(uint32_t a, uint32_t b) {
        int32_t sum = 0;
        for (int i = 0; i < 4; i++) sum += int8_t(a >> 8 * i) * int8_t(b >> 8 * i);
        return uint32_t(sum);
    }
    // 认识这条指令就返回 true，结果放进 rd；返回 false 就是非法指令
    bool operator()(uint32_t insn, uint32_t rs1, uint32_t rs2, uint32_t& rd) {
        // 不是 custom-0，或者 funct7 不是 0
        if ((insn & 0x7f) != 0x0b || insn >> 25 != 0) return false;
        switch (insn >> 12 & 7) {
        case 0: rd = dot4(rs1, rs2); return true;                        // dot4
        case 1: rd = acc += dot4(rs1, rs2); return true;                 // dot4a
        case 2: rd = acc, acc = rs1; return true;                        // accx
        default: return false;
        }
    }
    // 合法的指令，写成 funct7 << 25 | funct3 << 12：随机程序从这里挑
    static std::vector<uint32_t> encodings() { return {0u << 12, 1u << 12, 2u << 12}; }
};

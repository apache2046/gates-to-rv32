// tb_dpi.sv 里 import 的三个函数。真正干活的是 iss/ 里的模拟器，这里只给它套上一层 C 的外壳。
#include <memory>
#include <string>

// Verilator 照着 import 语句写出来的声明。类型或者方向对不上，链接时就说找不到函数，不用等到运行的时候崩溃
#include "Vtb_dpi__Dpi.h"
#include "lockstep.h"

static std::unique_ptr<Lockstep> iss;

int ref_load(const char* path) {
    iss = std::make_unique<Lockstep>(Config::small());
    return iss->load(path);
}

void ref_step(unsigned* pc, unsigned* insn, unsigned* rd, unsigned* rd_data, unsigned* next_pc) {
    const Retire& r = iss->hart.step();
    *pc = r.pc;
    *insn = r.insn;
    *rd = r.rd;
    *rd_data = r.rd_data;
    *next_pc = r.next_pc;
}

const char* ref_text(unsigned pc, unsigned insn) {
    static std::string text;       // 函数返回以后还有人要读它，不能是局部变量
    text = disasm(insn, pc);
    return text.c_str();
}

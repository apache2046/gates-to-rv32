// 只为测试 unpack()：Verilator 给出的 retire_t 拆开以后，每个字段都和 pack_top.sv 里写的一样。
#include <cstdio>

#include "Vpack_top.h"
#include "lockstep.h"

int main() {
    Vpack_top top;
    Retire r;
    int bad = 0;
    const auto is = [&](const char* name, uint32_t got, uint32_t want) {
        if (got != want) bad++, std::printf("FAIL  %s = %08x，应为 %08x\n", name, got, want);
    };
    top.which = 0;
    top.eval();
    is("valid", unpack(top.ret.data(), r), 1);
    is("pc", r.pc, 0x80001234), is("insn", r.insn, 0xdeadbeef),
        is("next_pc", r.next_pc, 0x01234567);
    is("rs1", r.rs1, 17), is("rs1_data", r.rs1_data, 0x89abcdef), is("rs2", r.rs2, 30),
        is("rs2_data", r.rs2_data, 0xfedcba98);
    is("rd", r.rd, 9), is("rd_data", r.rd_data, 0x76543210), is("mem_addr", r.mem_addr, 0x10000005);
    is("mem_rmask", r.mem_rmask, 3), is("mem_wmask", r.mem_wmask, 15);
    is("mem_rdata", r.mem_rdata, 0x5555aaaa), is("mem_wdata", r.mem_wdata, 0xc3c33c3c);
    is("trap", r.trap, 1), is("intr", r.intr, 0), is("cause", r.cause, 0x80000007);
    top.which = 1;
    top.eval();
    is("valid", unpack(top.ret.data(), r), 0);
    is("pc", r.pc, 0), is("rd", r.rd, 31), is("trap", r.trap, 0), is("intr", r.intr, 1),
        is("cause", r.cause, 0);
    if (!bad) std::printf("PASS  retire_t 拆包：每个字段都对\n");
    return bad != 0;
}

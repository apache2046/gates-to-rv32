// debugtest.h —— 调试口的测试（被 sim_sys.cpp 包含）。
//
// 随机程序照常逐条对照着跑，测试台扮演调试器，在随机的时刻把处理器停下来：
//   · 停下的位置、特权级、原因要和 ISS 此刻的状态一致；随便读几个寄存器、CSR、存储器，也要一致
//   · 改一改寄存器和存储器，ISS 那边跟着改；放开以后，后面的每一条指令仍然逐条比较
//   · 单步：恰好走一条；断点：硬件触发器和写进代码里的 ebreak 都要停得住，而且一次也不能漏
#pragma once

struct DebugCounts {
    uint64_t halts = 0, steps = 0, triggers = 0, ebreaks = 0, commands = 0, errors = 0, in_irq = 0;
    void print() const {
        std::printf("      停下 %llu 次，其中单步 %llu、硬件断点 %llu、ebreak %llu；"
                    "命令 %llu 条（故意出错 %llu 条）；刚好停在中断入口 %llu 次\n",
                    (unsigned long long)halts, (unsigned long long)steps,
                        (unsigned long long)triggers, (unsigned long long)ebreaks,
                    (unsigned long long)commands, (unsigned long long)errors,
                        (unsigned long long)in_irq);
    }
};

class Debugger {
public:
    Debugger(Machine& m, DebugCounts& n) : m(m), n(n) {}
    enum Kind { GPR, CSR, MEM };
    uint32_t armed = 0;                          // 正在等的硬件断点地址；0 = 没有
    bool armed_m = false, armed_u = false;

    // 命令：握手，等应答。err 为空时不允许出错
    uint32_t command(Kind kind, bool write, uint32_t addr, uint32_t data = 0, uint32_t size = 2,
                     bool* err = nullptr) {
        n.commands++;
        m.top->dbg_cmd[0] = data, m.top->dbg_cmd[1] = addr;
        m.top->dbg_cmd[2] = uint32_t(write) << 4 | uint32_t(kind) << 2 | size;
        m.top->dbg_cmd_valid = 1;
        bool accepted = false;
        for (int i = 0; i < 20000 && m.failure.empty(); i++) {
            m.top->eval();
            const bool fire = m.top->dbg_cmd_valid && m.top->dbg_cmd_ready;
            m.tick();
            if (fire) accepted = true, m.top->dbg_cmd_valid = 0;
            if (accepted && m.top->dbg_rsp_valid) {
                if (err) *err = m.top->dbg_rsp_err;
                else if (m.top->dbg_rsp_err) m.fail("调试命令报错，本来应当成功");
                if (kind == MEM && !(addr >> 31) && !m.top->dbg_rsp_err) claim(write, addr);
                return m.top->dbg_rsp_data;
            }
        }
        m.fail("调试命令没有应答");
        return 0;
    }
    // 调试器读写设备区，总线上也得恰好出现一次。它没有退休记录，在这里认领
    void claim(bool write, uint32_t addr) {
        if (m.device_log.size() != 1 || m.device_log.front().addr != addr
            || m.device_log.front().write != write)
            return m.fail("调试命令访问设备区，总线上却不是恰好一次");
        m.device_log.pop_front();
    }
    uint32_t csr(uint32_t num) { return command(CSR, false, num); }
    void csr_write(uint32_t num, uint32_t v) { command(CSR, true, num, v); }

    bool wait_halted(int limit = 400000) {
        for (int i = 0; i < limit && !m.top->dbg_halted && m.failure.empty() && !m.bus.finished;
             i++) step_clock();
        return m.top->dbg_halted && m.failure.empty();
    }
    void step_clock() {
        const uint64_t before = m.ls.hart.count;
        const uint32_t pc = m.ls.hart.pc, priv = m.ls.hart.priv;
        m.tick();
        // 断点的地址不允许被执行过去（中断入口的第一条除外：那时 ISS 还不知道中断来了）
        if (armed && m.ls.hart.count != before && pc == armed && m.last.pc == armed
            && (priv == PRIV_M ? armed_m : armed_u))
            m.fail("执行过了硬件断点的地址，却没有停下");
    }
    void resume() {
        // 等前一条命令彻底做完再放开
        m.top->dbg_resumereq = 1;
        m.tick();
        m.top->dbg_resumereq = 0;
        if (m.ls.hart.priv != PRIV_M && !irq_entry) m.ls.hart.mstatus &= ~uint32_t(MSTATUS_MPRV);
        for (int i = 0; i < 400000 && m.top->dbg_halted && m.failure.empty(); i++) m.tick();
    }

    // 两个触发器都关掉。不关的话，放开以后停在原地是正确的行为
    void disarm() {
        armed = 0;
        for (uint32_t i = 0; i < 2; i++) csr_write(0x7a0, i), csr_write(0x7a1, 0);
    }
    void arm(uint32_t i, uint32_t at, bool in_m, bool in_u) {
        const uint32_t control = 0x28001004u | uint32_t(in_m) << 6 | uint32_t(in_u) << 3;
        csr_write(0x7a0, i), csr_write(0x7a2, at), csr_write(0x7a1, control);
        if (csr(0x7a1) != control) m.fail("tdata1 读回来的和写进去的不同");
        armed = at, armed_m = in_m, armed_u = in_u;
    }
    // 停在中断入口：处理器已经进了 trap，ISS 要等下一条记录才知道
    bool irq_entry = false;

    void check_state(uint32_t want_cause) {
        n.halts++;
        const uint32_t dcsr = csr(0x7b0);
        dpc = csr(0x7b1);
        const uint32_t cause = dcsr >> 6 & 7;
        if (dcsr >> 28 != 4) m.fail("dcsr.debugver 不对");
        const uint32_t base = m.ls.hart.mtvec & ~3u;
        irq_entry = dpc != m.ls.hart.pc && dpc >= base && dpc <= base + 44;
        if (irq_entry) n.in_irq++;
        else {
            if (dpc != m.ls.hart.pc) m.fail("dpc 和 ISS 的 pc 不一致");
            if ((dcsr & 3) != m.ls.hart.priv) m.fail("dcsr.prv 不对");
        }
        if (want_cause && cause != want_cause)
            m.fail("dcsr.cause 是 " + std::to_string(cause) + "，应为 "
                   + std::to_string(want_cause));
        last_cause = cause;
    }
    uint32_t last_cause = 0, dpc = 0;

    void probe() {
        Hart& h = m.ls.hart;
        for (int i = m.rng.range(1, 5); i > 0 && m.failure.empty(); i--) {
            const uint32_t r = m.rng.below(32);
            if ((h.written >> r & 1) && command(GPR, false, r) != h.x[r])
                m.fail("调试口读到的寄存器和 ISS 不一致");
        }
        if (!irq_entry) {
            const std::pair<uint32_t, uint32_t> list[] = {
                {CSR_MSTATUS, h.mstatus}, {CSR_MEPC, h.mepc}, {CSR_MCAUSE, h.mcause},
                {CSR_MTVAL, h.mtval}, {CSR_MSCRATCH, h.mscratch}, {CSR_MIE, h.mie},
                {CSR_MTVEC, h.mtvec}, {CSR_MINSTRET, uint32_t(h.minstret)}};
            const auto& [num, want] = list[m.rng.below(8)];
            if (csr(num) != want)
                m.fail(std::string("调试口读到的 ") + csr_name(num) + " 和 ISS 不一致");
        }
        const auto memory = [&](uint32_t addr, uint32_t size) {
            uint32_t v = 0;
            std::memcpy(&v, m.ls.bus.at(addr), 4);
            return size == 2 ? v : v & ((1u << (8 << size)) - 1);
        };
        for (int i = m.rng.range(1, 6); i > 0 && m.failure.empty(); i--) {
            // 多数在 cache 区，少数在 uncached 的窗口里
            const uint32_t size = m.rng.below(3), base = m.cfg.reset_pc;
            const uint32_t near = base + RandomProgram::DATA + 0x1000 + m.rng.below(0x4000);
            const uint32_t far = base - 0x1000 + m.rng.below(0x1000);
            const uint32_t addr = (m.rng.chance(0.8) ? near : far) & ~((1u << size) - 1);
            if (m.rng.chance(0.4)) {                                     // 写：ISS 那边也写
                const uint32_t v = m.rng.next();
                command(MEM, true, addr, v, size);
                std::memcpy(m.ls.bus.at(addr), &v, 1u << size);
            }
            if (command(MEM, false, addr, 0, size) != memory(addr, size))
                m.fail("调试口读到的存储器和 ISS 不一致");
        }
        // 改一个寄存器：程序后面会用到
        if (m.rng.chance(0.3)) {
            const uint32_t r = 10 + m.rng.below(6), v = m.rng.next();
            command(GPR, true, r, v);
            h.x[r] = v;
        }
        if (m.rng.chance(0.3)) {
            bool err = false;
            n.errors++;
            const uint32_t k = m.rng.below(4);
            if (k == 0) command(MEM, false, 0x90000000, 0, 2, &err);
            else if (k == 1) command(MEM, true, m.cfg.reset_pc + 1, 0, 2, &err);
            else if (k == 2) command(CSR, false, 0x180, 0, 2, &err);     // satp：没有这个 CSR
            else command(CSR, true, 0xf14, 1, 2, &err);                  // 只读
            if (!err && m.failure.empty()) m.fail("这条调试命令应当报错，却成功了");
        }
    }

    Machine& m;
    DebugCounts& n;
};

bool debug_run(Machine& m, DebugCounts& counts, uint64_t max) {
    Debugger d(m, counts);
    Hart& h = m.ls.hart;
    bool ebreaks = false;
    if (m.rng.chance(0.2)) m.top->dbg_haltreq = 1;                       // 一出复位就停
    uint64_t next = m.top->dbg_haltreq ? 0 : uint64_t(m.rng.range(50, 4000));
    while (!m.bus.finished && m.failure.empty()) {
        if (max && m.cycle > max) { m.fail("到了 --max 规定的周期数"); break; }
        // 跑一段，或者被断点、ebreak 停住
        while (m.cycle < next && !m.top->dbg_halted && !m.bus.finished && m.failure.empty())
            d.step_clock();
        if (m.bus.finished || !m.failure.empty()) break;
        uint32_t want = 0;
        if (!m.top->dbg_halted) {
            m.top->dbg_haltreq = 1;
            if (!d.wait_halted()) break;
        }
        const bool requested = m.top->dbg_haltreq;
        m.top->dbg_haltreq = 0;
        for (int i = 0; i < 3; i++) m.tick();
        d.check_state(want);
        if (!m.failure.empty()) break;
        if (!requested && d.last_cause == 3) m.fail("没有请求，却说是被请求停下的");
        if (d.last_cause == 2) {
            counts.triggers++;
            // 和 dpc 比，不和 ISS 的 pc 比：断点可能就在中断 handler 的第一条上
            if (!d.armed || d.dpc != d.armed) m.fail("停在硬件断点上，但地址不对");
        }
        if (d.last_cause == 1) {                                         // 程序里的 ebreak：跳过去
            counts.ebreaks++;
            uint16_t code;
            std::memcpy(&code, m.ls.bus.at(h.pc), 2);
            h.pc += (code & 3) == 3 ? 4 : 2;
            d.csr_write(0x7b1, h.pc);
        }
        d.probe();

        // 单步几条
        if (m.rng.chance(0.4) && !d.irq_entry) {
            const uint32_t dcsr = d.csr(0x7b0);
            d.csr_write(0x7b0, dcsr | 4);
            for (int i = m.rng.range(1, 6); i > 0 && m.failure.empty() && !m.bus.finished; i--) {
                const uint64_t before = h.count;
                d.disarm();
                // 断点正好设在下一条上：单步停在那里，原因仍然是“单步”，
                // 断点要等那条指令真的要执行才算数
                if (m.rng.chance(0.4)) {
                    uint16_t code = 0;
                    if (m.ls.bus.in_ram(h.pc, 2)) std::memcpy(&code, m.ls.bus.at(h.pc), 2);
                    d.arm(m.rng.below(2), h.pc + ((code & 3) == 3 ? 4 : 2), true, true);
                }
                d.resume();
                for (int t = 0; t < 400000 && !m.top->dbg_halted && m.failure.empty()
                     && !m.bus.finished; t++) m.tick();
                if (m.bus.finished) break;
                for (int t = 0; t < 3; t++) m.tick();
                if (!m.top->dbg_halted) { m.fail("单步之后没有停下"); break; }
                d.check_state(0);
                if (d.last_cause == 1) {                                 // 单步踩在 ebreak 上
                    if (h.count != before) m.fail("ebreak 停下时，前面不该有指令提交");
                    uint16_t code;
                    std::memcpy(&code, m.ls.bus.at(h.pc), 2);
                    h.pc += (code & 3) == 3 ? 4 : 2;
                    d.csr_write(0x7b1, h.pc);
                    continue;
                }
                if (d.last_cause != 4) m.fail("单步之后 dcsr.cause 不是 4");
                if (h.count != before + 1)
                    m.fail("单步应当恰好走一条，实际走了 " + std::to_string(h.count - before)
                           + " 条");
                counts.steps++;
            }
            if (m.bus.finished || !m.failure.empty()) break;
            d.csr_write(0x7b0, d.csr(0x7b0) & ~4u);
        }

        // 程序断点：把 dpc 处的指令换成 ebreak，放开，应当原地停下；再换回来。前后都不执行 fence.i
        if (m.rng.chance(0.25) && !d.irq_entry && m.ls.bus.in_ram(h.pc, 2)) {
            const uint32_t dcsr = d.csr(0x7b0);
            d.csr_write(0x7b0, dcsr | 0x9000);                           // ebreakm、ebreaku
            const bool half = h.cfg.c;
            const uint32_t at = h.pc;
            const uint32_t old = d.command(Debugger::MEM, false, at & ~3u);
            if (half) d.command(Debugger::MEM, true, at, 0x9002, 1);
            else d.command(Debugger::MEM, true, at, 0x00100073, 2);
            d.disarm();
            d.resume();
            // 正在请求的中断会抢在 ebreak 前面：先跑完 handler，回来再停在这里
            for (int t = 0; t < 400000 && !m.top->dbg_halted && m.failure.empty(); t++) m.tick();
            if (!m.top->dbg_halted) { m.fail("写进代码里的 ebreak 没有停住处理器"); break; }
            for (int t = 0; t < 3; t++) m.tick();
            d.check_state(1);
            if (h.pc != at) m.fail("停在 ebreak 上，但不是放断点的地方");
            d.command(Debugger::MEM, true, at & ~3u, old, 2);
            d.csr_write(0x7b0, (d.csr(0x7b0) & ~0x9000u) | (dcsr & 0x9000));
            counts.ebreaks++;
        }
        if (!m.failure.empty()) break;

        // 下一轮：换一个硬件断点，也许让程序自己的 ebreak 停下来
        if (m.rng.chance(0.6) && !d.irq_entry) {
            d.disarm();
            // 断点设在接下来大概会经过的地方；不能就是 dpc，否则一放开又停在原地
            uint32_t at = h.pc + 2 * uint32_t(m.rng.range(1, 60));
            if (!h.cfg.c) at &= ~3u, at += at == h.pc ? 4 : 0;
            const bool in_m = m.rng.chance(0.8), in_u = m.rng.chance(0.8);
            d.arm(m.rng.below(2), at, in_m, in_u);
        } else {
            d.disarm();
        }
        ebreaks = m.rng.chance(0.5);
        d.csr_write(0x7b0, (d.csr(0x7b0) & ~0x9004u) | (ebreaks ? 0x9000 : 0));
        d.resume();
        next = m.cycle + uint64_t(m.rng.range(20, 6000));
    }
    m.top->dbg_haltreq = 0;
    if (m.failure.empty() && !m.bus.finished) m.fail("没有跑到结尾");
    return m.failure.empty();
}

// caches.h —— 同时模拟一排大小不同的 cache，只数命中和 miss，不管数据。
// 组织方式和 core_sys 的默认值一样：两路组相联，一行 16 字节，换掉最久没有用的那一路；写 miss 也把整行读进来。
#pragma once
#include <cstdio>
#include <vector>

#include "rv32.h"

struct Cache {
    uint32_t sets, bytes;
    std::vector<uint32_t> tag;                   // 每组两个；[0] 是最近用过的那一路。行号加 1，0 表示空
    std::vector<uint8_t> dirty;
    uint64_t access = 0, miss = 0, writeback = 0;
    explicit Cache(uint32_t size) : sets(size / 32), bytes(size), tag(2 * sets), dirty(2 * sets) {}
    void look(uint32_t addr, bool write) {
        const uint32_t line = (addr >> 4) + 1, set = (addr >> 4) % sets * 2;
        access++;
        if (tag[set] != line) {
            if (tag[set + 1] != line) {          // 两路都不是：换掉 [1]
                miss++;
                writeback += dirty[set + 1];
                tag[set + 1] = line, dirty[set + 1] = 0;
            }
            std::swap(tag[set], tag[set + 1]), std::swap(dirty[set], dirty[set + 1]);
        }
        dirty[set] |= write;
    }
    void clear(bool data) {                      // fence.i：D-cache 把脏行写回并清空，I-cache 只清空
        for (size_t i = 0; i < tag.size(); i++) writeback += data && dirty[i], tag[i] = 0, dirty[i] = 0;
    }
};

struct Caches {
    std::vector<Cache> insn, data;
    uint32_t last_word = 1;
    uint64_t count = 0;
    Caches() { for (uint32_t kb = 1; kb <= 64; kb *= 2) insn.emplace_back(kb << 10), data.emplace_back(kb << 10); }
    void add(const Retire& r) {
        count++;
        if ((r.pc >> 2) != last_word) for (Cache& c : insn) c.look(r.pc, false);     // 一个字里的两条 16 位指令只取一次
        last_word = r.pc >> 2;
        if ((r.mem_rmask || r.mem_wmask) && r.mem_addr >> 31) for (Cache& c : data) c.look(r.mem_addr, r.mem_wmask != 0);
        if ((r.insn & 0x707f) == 0x100f) {
            for (Cache& c : data) c.clear(true);
            for (Cache& c : insn) c.clear(false);
        }
    }
    void report() const {
        std::printf("cache（两路，一行 16 字节）\n    大小   I-cache miss 率   每千条指令   D-cache miss 率   每千条指令   写回\n");
        for (size_t i = 0; i < insn.size(); i++)
            std::printf("%4u KiB   %12.2f%%   %10.1f   %12.2f%%   %10.1f   %8llu\n", insn[i].bytes >> 10, 100.0 * double(insn[i].miss) / double(insn[i].access),
                        1000.0 * double(insn[i].miss) / double(count), 100.0 * double(data[i].miss) / double(data[i].access),
                        1000.0 * double(data[i].miss) / double(count), (unsigned long long)data[i].writeback);
    }
};

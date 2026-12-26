// fat_test.cpp —— 在你的电脑上查 fat.c：随机造几千张卡，每一张都认、都列、每个文件都读，和造卡的时候记下来的比。
//   fat_test [多少张] [从第几张]         不通过的那一张会说出它长什么样；只重做那一张：fat_test 1 编号
// 卡是假的：只记住写过的扇区，所以“2 GB 的卡”也只占一点点内存。
#include <array>
#include <cstdarg>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <map>
#include <random>
#include <set>
#include <string>
#include <vector>

#include "fat.h"

namespace {
using Sector = std::array<uint8_t, 512>;
std::mt19937 rng;
uint32_t pick(uint32_t a, uint32_t b) { return a + rng() % (b - a + 1); }
bool chance(int percent) { return pick(1, 100) <= uint32_t(percent); }

struct File { std::string name, show; std::vector<uint8_t> data; bool cut = false; };
struct Card {
    std::map<uint32_t, Sector> s;
    std::vector<File> files;
    std::vector<std::string> not_files;                            // 子目录、卷标、删掉的：叫这些名字的都不是文件
    uint32_t start = 0, total = 0, per = 1, bad = ~0u;             // bad：这个扇区读不出来
    int want = 0;                                                  // fat_open 应当返回什么
    std::string kind;
    void put(uint32_t n, uint32_t at, uint32_t v, int bytes) { for (int i = 0; i < bytes; i++) s[n][at + uint32_t(i)] = uint8_t(v >> 8 * i); }
} card;
uint32_t reads = 0, outside = 0;
int show = 0;

int reader(uint32_t n, uint8_t* to) {
    reads++;
    if (n == card.bad) return 1;
    if (n >= card.start + card.total && n != 0) { outside++; return 1; }
    const auto it = card.s.find(n);
    if (it != card.s.end()) std::memcpy(to, it->second.data(), 512);
    else for (uint32_t i = 0; i < 512; i++) to[i] = uint8_t(n * 7 + i * 31 + 0xc3);      // 没有写过的扇区是乱的
    return 0;
}

std::string name11(std::set<std::string>& used) {                  // 目录里的写法：8 + 3，补空格
    static const char SET[] = "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-~";
    for (;;) {
        std::string n(11, ' ');
        const uint32_t a = pick(1, 8), b = chance(20) ? 0 : pick(1, 3);
        for (uint32_t i = 0; i < a; i++) n[i] = SET[pick(0, sizeof SET - 2)];
        for (uint32_t i = 0; i < b; i++) n[8 + i] = SET[pick(0, sizeof SET - 2)];
        if (used.insert(n).second) return n;
    }
}
std::string pretty(const std::string& n) {
    std::string a = n.substr(0, 8), b = n.substr(8);
    a.erase(a.find_last_not_of(' ') + 1), b.erase(b.find_last_not_of(' ') + 1);
    return b.empty() ? a : a + "." + b;
}

void make_card() {
    card = Card();
    const uint32_t what = pick(1, 100);
    const bool fat12 = what > 86 && what <= 90, fat32 = what > 90 && what <= 94, blank = what > 94 && what <= 96, sick = what > 96;
    static const uint32_t EDGE[] = {4085, 4086, 65523, 65524};
    uint32_t clusters = fat12 ? (chance(50) ? 4084 : pick(300, 4084)) : fat32 ? (chance(50) ? 65525 : pick(65525, 200000)) : chance(25) ? EDGE[pick(0, 3)] : pick(4085, 65524);
    card.per = 1u << pick(0, 6);
    const uint32_t reserved = chance(50) ? 1 : pick(1, 40), copies = pick(1, 2), entries = 16 * pick(1, 32), root = entries / 16;
    const uint32_t each = (clusters + 2 + 255) / 256 + pick(0, 3), data = reserved + copies * each + root;
    card.total = data + clusters * card.per + pick(0, card.per - 1);
    card.start = chance(30) ? 0 : pick(1, 1'000'000);
    const uint32_t at = card.start, fat = at + reserved, dir = fat + copies * each, body = at + data;
    if (at) {                                                      // 分区表：四项里有一项是它，别的是空的或者别人的
        Sector& m = card.s[0];
        m.fill(0);
        if (chance(50)) m[0] = 0xeb, m[1] = 0x3c;                  // 开头像一个首扇区，其实不是
        const uint32_t mine = pick(0, 3);
        static const uint8_t OURS[] = {0x04, 0x06, 0x0e}, OTHERS[] = {0x00, 0x83, 0x82, 0x0b, 0x07};
        for (uint32_t k = 0; k < 4; k++) {
            card.put(0, 446 + 16 * k + 4, k == mine ? OURS[pick(0, 2)] : OTHERS[pick(0, 4)], 1);
            card.put(0, 446 + 16 * k + 8, k == mine ? at : pick(1, at), 4);
        }
        card.put(0, 510, 0xaa55, 2);
    }
    Sector& b = card.s[at];
    for (uint8_t& v : b) v = uint8_t(rng());
    b[0] = 0xeb, b[1] = 0x3c, b[2] = 0x90;
    card.put(at, 11, 512, 2), card.put(at, 13, card.per, 1), card.put(at, 14, reserved, 2), card.put(at, 16, copies, 1), card.put(at, 17, entries, 2);
    card.put(at, 19, card.total < 65536 ? card.total : 0, 2), card.put(at, 22, fat32 ? 0 : each, 2), card.put(at, 32, card.total < 65536 ? rng() : card.total, 4);
    card.put(at, 510, blank ? 0 : 0xaa55, 2);
    for (uint32_t i = 0; i < copies * each; i++) card.s[fat + i].fill(0);
    for (uint32_t i = 0; i < root; i++) card.s[dir + i].fill(0);
    const auto link = [&](uint32_t c, uint32_t to) { for (uint32_t k = 0; k < copies; k++) card.put(fat + k * each + c / 256, c % 256 * 2, to, 2); };
    if (!fat12 && !fat32) link(0, 0xfff8), link(1, 0xffff);
    card.want = fat12 || fat32 || blank ? FAT_NONE : 0;
    card.kind = fat12 ? "FAT12" : fat32 ? "FAT32" : blank ? "没有 55 AA" : "FAT16";
    if (card.want) return;

    // ── 根目录：文件里夹着卷标、长文件名、子目录、删掉的 ──
    std::set<std::string> names;
    std::set<uint32_t> taken;
    const auto free_one = [&](uint32_t near) {                     // 一半的时候紧挨着上一簇，一半的时候随便跳
        uint32_t c = near && chance(50) ? near + 1 : pick(2, clusters + 1);
        while (c < 2 || c > clusters + 1 || !taken.insert(c).second) c = pick(2, clusters + 1);
        return c;
    };
    const uint32_t fill = chance(10) ? entries : pick(0, std::min(entries, 24u));      // 有时候根目录是满的，最后没有 00
    for (uint32_t e = 0; e < fill; e++) {
        const uint32_t sec = dir + e / 16, off = e % 16 * 32;
        const std::string n = name11(names);
        for (uint32_t i = 0; i < 32; i++) card.put(sec, off + i, i < 11 ? uint8_t(n[i]) : uint8_t(rng()), 1);
        const uint32_t sort = pick(1, 100);
        uint8_t attr = uint8_t(pick(0, 7) | (chance(50) ? 0x20 : 0));                  // 只读、隐藏、系统、存档：都还是文件
        if (sort <= 12) card.put(sec, off, 0xe5, 1);
        else if (sort <= 18) attr = 0x08 | (attr & 0x20);
        else if (sort <= 26) attr = 0x0f, card.put(sec, off, uint8_t(0x41 + pick(0, 3)), 1);
        else if (sort <= 34) attr = uint8_t(attr | 0x10);
        card.put(sec, off + 11, attr, 1);
        if (sort <= 34) { card.not_files.push_back(pretty(n)); continue; }
        File f{n, pretty(n), {}, false};
        const uint32_t bytes = card.per * 512, len = chance(12) ? 0 : chance(20) ? bytes * pick(1, 3) : pick(1, std::min(bytes * 5, 90'000u));
        f.data.resize(len);
        for (uint8_t& v : f.data) v = uint8_t(rng());
        uint32_t c = 0;
        const uint32_t need = (len + bytes - 1) / bytes;
        const uint32_t snap = sick && need && chance(60) ? pick(0, need - 1) : ~0u;     // 链子在这里断掉
        if (!len) card.put(sec, off + 26, 0, 2);
        for (uint32_t k = 0; k < need; k++) {
            static const uint32_t WRONG[] = {0, 1, 0xfff7, 0xffff};
            const uint32_t broken = chance(30) && clusters < 65000 ? clusters + 2 : WRONG[pick(0, 3)];
            const uint32_t now = k == snap ? broken : free_one(c);
            if (k) link(c, now); else card.put(sec, off + 26, now, 2);
            if (k == snap) { f.cut = true; break; }
            c = now;
            for (uint32_t i = 0; i < card.per; i++) {
                Sector& q = card.s[body + (c - 2) * card.per + i];
                const uint32_t from = (k * card.per + i) * 512;
                for (uint32_t j = 0; j < 512; j++) q[j] = from + j < len ? f.data[from + j] : 0xee;
            }
            if (k + 1 == need) link(c, chance(50) ? 0xffff : pick(0xfff8, 0xffff));
        }
        card.put(sec, off + 28, len, 4);
        card.files.push_back(f);
    }
    if (fill < entries) {                                          // 00 后面的都不算数，哪怕看上去像一个文件
        card.put(dir + fill / 16, fill % 16 * 32, 0, 1);
        if (fill + 1 < entries) {
            const std::string n = name11(names);
            for (uint32_t i = 0; i < 32; i++) card.put(dir + (fill + 1) / 16, (fill + 1) % 16 * 32 + i, i < 11 ? uint8_t(n[i]) : 0, 1);
            card.not_files.push_back(pretty(n));
        }
    }
    if (sick) card.kind = "FAT16，有的文件链子断了";
}

[[noreturn]] void fail(const char* fmt, ...) {
    va_list a;
    va_start(a, fmt);
    std::printf("FAIL  第 %d 张卡（%s，%s，一簇 %u 个扇区）：", show, card.kind.c_str(), card.start ? "有分区表" : "没有分区表", card.per);
    std::vprintf(fmt, a);
    std::printf("\n");
    std::exit(1);
}

std::vector<std::pair<std::string, uint32_t>> listed;
void each(const char* name, uint32_t size) { listed.push_back({name, size}); }
}  // namespace

int main(int argc, char** argv) {
    const int cards = argc > 1 ? std::atoi(argv[1]) : 3000, first = argc > 2 ? std::atoi(argv[2]) : 1;
    uint64_t n_files = 0, n_bytes = 0, n_not = 0, n_cut = 0;
    for (show = first; show < first + cards; show++) {
        rng.seed(uint32_t(show));
        make_card();
        int r = fat_open(reader);
        if (r != card.want) fail("fat_open 返回 %d，应当是 %d", r, card.want);
        if (r) { n_not++; continue; }
        listed.clear();
        r = fat_list(each);
        if (r != int(card.files.size())) fail("fat_list 返回 %d，卡里有 %d 个文件", r, int(card.files.size()));
        for (size_t i = 0; i < card.files.size(); i++)
            if (listed.size() != card.files.size() || listed[i].first != card.files[i].show || listed[i].second != card.files[i].data.size())
                fail("fat_list 报的第 %d 个文件不对，应当是 %s，%d 个字节", int(i + 1), card.files[i].show.c_str(), int(card.files[i].data.size()));
        for (const File& f : card.files) {
            const uint32_t len = uint32_t(f.data.size()), room = chance(60) ? len : len + pick(1, 3000);
            std::vector<uint8_t> to(room + 64, 0xa5);
            std::string ask = f.show;
            for (char& c : ask) if (chance(50) && c >= 'A' && c <= 'Z') c = char(c + 32);
            r = fat_load(ask.c_str(), to.data(), room);
            if (r != (f.cut ? FAT_BROKEN : int(len))) fail("fat_load(\"%s\") 返回 %d，应当是 %d", ask.c_str(), r, f.cut ? FAT_BROKEN : int(len));
            for (uint32_t i = 0; !f.cut && i < len; i++) if (to[i] != f.data[i]) fail("%s 的第 %u 个字节是 %02x，应当是 %02x", f.show.c_str(), i, to[i], f.data[i]);
            for (uint32_t i = f.cut ? room : len; i < to.size(); i++) if (to[i] != 0xa5) fail("%s 只有 %u 个字节，却写到了第 %u 个", f.show.c_str(), len, i);
            if (len) {
                std::fill(to.begin(), to.end(), 0xa5);
                r = fat_load(f.show.c_str(), to.data(), len - 1);
                if (r != FAT_NO_ROOM) fail("%s 有 %u 个字节，只给 %u 个的地方，fat_load 返回 %d", f.show.c_str(), len, len - 1, r);
                for (uint8_t v : to) if (v != 0xa5) fail("地方不够，应当一个字节也不写");
            }
            n_files++, n_bytes += len, n_cut += f.cut;
        }
        uint8_t none[8];
        for (const std::string& n : card.not_files) {
            bool real = false;
            for (const File& f : card.files) real |= f.show == n;
            if (!real && (r = fat_load(n.c_str(), none, 0)) != FAT_NONE) fail("%s 不是文件（卷标、子目录、删掉的，或者在 00 后面），fat_load 却返回 %d", n.c_str(), r);
        }
        if ((r = fat_load("NOSUCH.FIL", none, 0)) != FAT_NONE) fail("没有 NOSUCH.FIL，fat_load 返回 %d", r);
        if (!card.files.empty() && (r = fat_load("ABCDEFGHIJK", none, 0)) != FAT_NONE) fail("ABCDEFGHIJK 有 11 个字符，不可能是文件名，fat_load 返回 %d", r);
        // 有一个扇区读不出来：不许当成没有事
        card.bad = card.start;
        if ((r = fat_open(reader)) != FAT_BROKEN) fail("首扇区读不出来，fat_open 返回 %d", r);
        card.bad = ~0u;
        if (fat_open(reader)) fail("第二次 fat_open 不成功");
        if (outside) fail("读了卡外面的扇区");
    }
    std::printf("PASS  fat.c：%d 张随机的卡，其中 %d 张不是 FAT16；%llu 个文件、%.1f MB 都读对了，%llu 个链子断了的都认出来了\n", cards, int(n_not), (unsigned long long)n_files, double(n_bytes) / 1e6,
                (unsigned long long)n_cut);
    return 0;
}

// 参考答案：从 FAT16 的存储卡上读文件。
// 只留一个扇区的缓冲：目录和 FAT 都经过它，文件的内容直接读到目的地。
#include "fat.h"

static sector_reader rd;
static uint8_t  buf[512];
static uint32_t held;                       // buf 里是哪个扇区；全 1 = 哪个也不是
static uint32_t fat_at, root_at, data_at;   // FAT、根目录、数据区从哪里开始
static uint32_t entries, clusters, per;     // 根目录几项，一共几簇，一簇几个扇区

static int fetch(uint32_t sector)
{
    if (sector == held)
        return 0;
    held = ~0u;
    if (rd(sector, buf))
        return FAT_BROKEN;
    held = sector;
    return 0;
}

static uint32_t u16(uint32_t at) { return buf[at] + 256u * buf[at + 1]; }
static uint32_t u32(uint32_t at) { return u16(at) | u16(at + 2) << 16; }

enum { NOT_FIRST = 1 };                     // 这个扇区根本不是首扇区

// 从这个扇区开始的，是不是一个 FAT16
static int volume(uint32_t at)
{
    if (fetch(at))
        return FAT_BROKEN;
    if (u16(510) != 0xaa55 || u16(11) != 512)
        return NOT_FIRST;
    per = buf[13];
    if (per == 0 || (per & (per - 1)) || !buf[16] || !u16(22))
        return FAT_NONE;
    const uint32_t total = u16(19) ? u16(19) : u32(32);
    entries = u16(17);
    fat_at  = at + u16(14);
    root_at = fat_at + buf[16] * u16(22);
    data_at = root_at + (entries * 32 + 511) / 512;
    if (total <= data_at - at)
        return FAT_NONE;
    clusters = (total - (data_at - at)) / per;
    return clusters >= 4085 && clusters < 65525 ? 0 : FAT_NONE;
}

int fat_open(sector_reader read)
{
    rd   = read;
    held = ~0u;
    int r = volume(0);
    for (uint32_t k = 0; k < 4 && r == NOT_FIRST; k++) {        // 那就当它是分区表
        if (fetch(0))
            return FAT_BROKEN;
        const uint8_t kind = buf[446 + 16 * k + 4];
        const int fat16 = kind == 0x04 || kind == 0x06 || kind == 0x0e;
        if (u16(510) == 0xaa55 && fat16)
            r = volume(u32(446 + 16 * k + 8));
    }
    return r == NOT_FIRST ? FAT_NONE : r;
}

// 往后找下一个文件。n 是从第几项找起；找到了，n 指着它后面一项。
// 返回它在 buf 里的位置，没有了返回 FAT_NONE
static int next_file(uint32_t *n)
{
    while (*n < entries) {
        if (fetch(root_at + *n / 16))
            return FAT_BROKEN;
        const uint32_t at = *n % 16 * 32;
        ++*n;
        if (buf[at] == 0)
            break;
        if (buf[at] != 0xe5 && !(buf[at + 11] & 0x18))
            return (int)at;
    }
    return FAT_NONE;
}

int fat_list(void (*each)(const char *name, uint32_t size))
{
    int count = 0, at;
    for (uint32_t n = 0; (at = next_file(&n)) >= 0; count++) {
        char name[13], *p = name;
        for (int i = 0; i < 11; i++) {
            if (i == 8 && buf[at + 8] != ' ')
                *p++ = '.';
            if (buf[at + i] != ' ')
                *p++ = (char)buf[at + i];
        }
        *p = 0;
        const uint32_t size = u32((uint32_t)at + 28);
        each(name, size);                   // 它也许会把 buf 换掉，size 要先取出来
    }
    return at == FAT_BROKEN ? FAT_BROKEN : count;
}

int fat_load(const char *name, uint8_t *to, uint32_t room)
{
    char want[11];                          // 名字换成目录里的写法
    int i = 0;
    for (; i < 11 && *name; name++) {
        if (*name == '.') {
            while (i < 8)
                want[i++] = ' ';
        } else if (i == 8 && name[-1] != '.')
            return FAT_NONE;                // 名字超过 8 个字符
        else {
            const char ch = *name;
            want[i++] = (char)(ch >= 'a' && ch <= 'z' ? ch - 32 : ch);
        }
    }
    if (*name)
        return FAT_NONE;
    while (i < 11)
        want[i++] = ' ';

    uint32_t n = 0;
    int at;
    for (;;) {
        if ((at = next_file(&n)) < 0)
            return at;
        for (i = 0; i < 11 && (char)buf[at + i] == want[i]; i++) { }
        if (i == 11)
            break;
    }
    const uint32_t size = u32((uint32_t)at + 28);
    uint32_t c = u16((uint32_t)at + 26), left = size;
    if (size > room)
        return FAT_NO_ROOM;
    while (left) {
        if (c < 2 || c >= clusters + 2)     // 空的、坏的、到头的标记，都在范围外面
            return FAT_BROKEN;
        for (uint32_t s = 0; s < per && left; s++) {
            const uint32_t sector = data_at + (c - 2) * per + s;
            const uint32_t take = left < 512 ? left : 512;
            if (take == 512) {
                if (rd(sector, to))
                    return FAT_BROKEN;
            } else {                        // 最后一个扇区不满：经过 buf 再抄
                if (fetch(sector))
                    return FAT_BROKEN;
                for (uint32_t k = 0; k < take; k++)
                    to[k] = buf[k];
            }
            to += take, left -= take;
        }
        if (left) {
            if (fetch(fat_at + c / 256))
                return FAT_BROKEN;
            c = u16(c % 256 * 2);
        }
    }
    return (int)size;
}

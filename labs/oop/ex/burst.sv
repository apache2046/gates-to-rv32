// 练习 burst：补上约束，让 randomize() 只产生合法的 burst。
// 一次 burst 从 addr 开始，连续传 len 个数据，每个 4 字节。规矩：
//   1. addr 是 4 的倍数
//   2. len 在 1 到 16 之间，每一种长度都要有机会出现
//   3. 整段落在同一个 256 字节的块里，不许跨过去；恰好用到块的最后一个字节是可以的
//   4. 大约一半的 burst 只传 1 个数据
//   5. write 为 1 时，len 不超过 8
package burst_pkg;
    class burst;
        rand bit [15:0] addr;
        rand bit [4:0]  len;
        rand bit        write;

        constraint c_len { len > 0; }            // 只写了一点点，其余由你补上
    endclass
endpackage

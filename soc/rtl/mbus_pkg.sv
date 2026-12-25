// mbus：芯片内部的主总线。主设备（处理器的两个口、DMA、显示……）发起访问，从设备（RAM、外设桥……）回应。
//
// 一次访问分三段，每一段各有一对 valid / ready：
//   请求    a_*   一次访问一拍：从哪个地址开始、读还是写、一共几拍数据
//   写数据  w_*   写才有，共 a_len + 1 拍，最后一拍 w_last = 1。可以比请求先举起来，也可以后举
//   响应    r_*   读：a_len + 1 拍，最后一拍 r_last = 1；写：全部写完之后一拍，r_last = 1
//
// 规矩（mbus_rules.sv 把它们写成了电路，仿真和形式验证都用那一份来查）：
//   1. valid 举起来就不许撤，内容不许变，直到 ready 也是 1 的那个时钟沿
//   2. valid 不许等 ready；ready 可以等 valid
//   3. 拍数是 1、2、4 … 256。多于一拍时，起始地址对齐到整个 burst 的大小；只有一拍时，地址可以指向任何一个字节
//   4. 响应不许早于请求被收下；写的响应还要等最后一拍写数据被收下
//   5. 一个口上同一时间只有一次访问：最后一拍响应被取走之后，才收下一个请求
package mbus_pkg;
    // 主设备 → 从设备
    typedef struct packed {
        logic        a_valid;
        logic [31:0] a_addr;       // 字节地址
        logic        a_write;
        logic [7:0]  a_len;        // 数据的拍数 − 1，一拍是一个 32 位的字
        logic        w_valid;
        logic [31:0] w_data;
        logic [3:0]  w_strb;       // 第 i 位为 1：写第 i 个字节
        logic        w_last;
        logic        r_ready;
    } req_t;

    // 从设备 → 主设备
    typedef struct packed {
        logic        a_ready;
        logic        w_ready;
        logic        r_valid;
        logic [31:0] r_data;
        logic        r_err;        // 这一拍失败了：没有这个地址，或者从设备拒绝
        logic        r_last;
    } rsp_t;

    // 两束线各有多少根。互连里用数组装很多束，数组的元素写成普通的位向量，用的时候再赋给 req_t / rsp_t 类型的变量。
    // 只接一个口的模块用不到这两个数，所以关掉“参数没有用到”的警告
    /* verilator lint_off UNUSEDPARAM */
    localparam int REQ_W = 81;
    localparam int RSP_W = 37;
    /* verilator lint_on UNUSEDPARAM */
endpackage

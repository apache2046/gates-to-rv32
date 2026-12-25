// 功能覆盖：哪些情形必须出现过。每个时钟周期采样一次。
class coverage;
    int       level = 0;                         // 按握手推算，队列里有几个
    int       stall = 0;                         // 队首已经等了几个周期
    int       done_stall;                        // 刚结束的那次等待有多长
    bit       iv, ir, ov, ordy;
    bit [7:0] data;

    covergroup cg;                               // 每个周期：队列有多满，两侧各在做什么
        cp_level: coverpoint level {
            bins empty = {0};
            bins low   = {[1:7]};
            bins high  = {[8:15]};
            bins full  = {16};
        }
        cp_in: coverpoint {iv, ir} {
            bins idle    = {2'b00, 2'b01};
            bins push    = {2'b11};
            bins blocked = {2'b10};              // 想写，队列不让
        }
        cp_out: coverpoint {ov, ordy} {
            bins idle = {2'b00, 2'b01};
            bins pop  = {2'b11};
            bins held = {2'b10};                 // 有数据，没人取
        }
        level_in: cross cp_level, cp_in {        // 不可能的组合不算进分母
            ignore_bins a = binsof(cp_level.full) && binsof(cp_in.push);
            ignore_bins b = !binsof(cp_level.full) && binsof(cp_in.blocked);
        }
        level_out: cross cp_level, cp_out {
            ignore_bins a = binsof(cp_level.empty) && !binsof(cp_out.idle);
            ignore_bins b = !binsof(cp_level.empty) && binsof(cp_out.idle);
        }
        in_out: cross cp_in, cp_out {
`ifdef CLOSED                                    // make class CLOSED=1
            ignore_bins a = binsof(cp_in.blocked) && binsof(cp_out.idle);        // 满了就一定有数据可读
`endif
        }
    endgroup

    covergroup cg_data;                          // 只在真的写入时采样
        cp_data: coverpoint data {
            bins zero  = {0};
            bins ones  = {255};
            bins other = {[1:254]};
        }
    endgroup

    covergroup cg_stall;                         // 队首每等完一次，采样一次
        cp_stall: coverpoint done_stall {
            bins one   = {1};
            bins short_ = {[2:4]};
            bins long_ = {[5:11]};
            bins huge_ = {[12:1000]};
        }
    endgroup

    function new();
        cg       = new;
        cg_data  = new;
        cg_stall = new;
    endfunction

    function void sample(bit iv, ir, bit [7:0] data, bit ov, ordy);
        this.iv = iv; this.ir = ir; this.data = data; this.ov = ov; this.ordy = ordy;
        cg.sample();
        if (iv && ir) cg_data.sample();
        if (ov && !ordy) stall++;
        else if (stall > 0) begin
            done_stall = stall;
            cg_stall.sample();
            stall = 0;
        end
        level += int'(iv && ir) - int'(ov && ordy);
    endfunction

    // 8 个覆盖点和交叉，各占一份
    function real pct();
        return (cg.get_inst_coverage() * 6 + cg_data.get_inst_coverage() + cg_stall.get_inst_coverage()) / 8.0;
    endfunction
endclass

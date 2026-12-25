// 同一条规矩“等待期间数据不许变”，三个人各写了一遍。三条都能编译，跑起来也都不报错。
module vacuous (
    input logic       clk,
    input logic       rst,
    input logic       valid,
    input logic       ready,
    input logic [7:0] data
);
    // 甲
    p_a: assert property (@(posedge clk) disable iff (rst)
        valid && !ready |=> $stable(data)) else err_a++;

    // 乙：从一个低有效复位的项目里抄来的
    p_b: assert property (@(posedge clk) disable iff (!rst)
        valid && !ready |=> $stable(data)) else err_b++;

    // 丙：想说“valid 举起来之后，过了一个周期还没被收下”
    p_c: assert property (@(posedge clk) disable iff (rst)
        $rose(valid) && $past(valid) && !ready |=> $stable(data)) else err_c++;

    // 每条断言配一句 cover：把“如果”那一半抄过来，数它成立过几次
    c_a: cover property (@(posedge clk) disable iff (rst)  valid && !ready) seen_a++;
    c_b: cover property (@(posedge clk) disable iff (!rst) valid && !ready) seen_b++;
    c_c: cover property (@(posedge clk) disable iff (rst)
        $rose(valid) && $past(valid) && !ready) seen_c++;

    int err_a = 0, err_b = 0, err_c = 0, seen_a = 0, seen_b = 0, seen_c = 0;
    final begin
        $display("甲：前件成立 %4d 次，报错 %3d 次", seen_a, err_a);
        $display("乙：前件成立 %4d 次，报错 %3d 次", seen_b, err_b);
        $display("丙：前件成立 %4d 次，报错 %3d 次", seen_c, err_c);
    end
endmodule

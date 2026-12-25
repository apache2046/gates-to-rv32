// 结束仿真的几种办法。+how= 选一种；后面那句 $display 用来看它还会不会往下走
module stops;
    int how = 0;
    initial begin
        if (!$value$plusargs("how=%d", how)) $display("用 +how= 选一种");
        #5;
        case (how)
            1: $finish;
            2: $stop;
            3: $fatal(1, "原因");
            4: $error("原因");
            5: assert (how == 0);
            6: assert (how == 0) else $fatal(1, "原因");
            7: $warning("原因");
            default: ;                                  // 什么都不写：没有事可做了，自己结束
        endcase
        #1 $display("还在往下走");
    end
endmodule

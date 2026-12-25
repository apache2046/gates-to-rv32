// typedef 给类型起名字，enum 给一组值起名字
`timescale 1ns/1ps
module tb_names;
    typedef logic [7:0] byte_t;                             // byte_t 就是“8 位”
    typedef enum logic [1:0] {IDLE, RUN, DONE} step_t;      // IDLE = 00，RUN = 01，DONE = 10

    byte_t data = 8'hA5;
    step_t step = RUN;

    initial begin
        #1 $display("data = %h，%0d 位", data, $bits(byte_t));
        $display("step = %b，名字是 %s", step, step.name());
        $finish;
    end
endmodule

package p;
    typedef enum logic {IDLE, RUN} state_t;
endpackage
module sub (output p::state_t s);
    assign s = p::RUN;
endmodule
module t;
    p::state_t s, now;
    sub u (.s);
    initial begin
        #1 now = s;
        if (now.name() == "RUN") $display("PASS");
    end
endmodule

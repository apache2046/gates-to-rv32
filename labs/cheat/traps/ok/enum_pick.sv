module t;
    typedef enum logic {IDLE, RUN} state_t;
    logic go = 1'b1;
    state_t s;
    always_comb if (go) s = RUN; else s = IDLE;
    initial #1 if (s == RUN) $display("PASS");
endmodule

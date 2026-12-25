// scoreboard：每读出一个，就和“写进去的里面最老的那个”比。它自己不碰任何信号。
class scoreboard;
    mailbox #(bit [7:0]) wrote, read;
    int                  matched = 0, errors = 0;

    function new(mailbox #(bit [7:0]) wrote, read);
        this.wrote = wrote;
        this.read  = read;
    endfunction

    task run();
        bit [7:0] want, got;
        forever begin
            read.get(got);
            if (wrote.try_get(want) == 0)
                fail($sformatf("第 %0d 次读出 %h，可是写进去的已经全读完了", matched + errors + 1, got));
            else if (got != want)
                fail($sformatf("第 %0d 次读出 %h，应为 %h", matched + errors + 1, got, want));
            else
                matched++;
        end
    endtask

    function void fail(string why);
        errors++;
        if (errors <= 3) $display("FAIL  %0t：%s", $time, why);
    endfunction
endclass

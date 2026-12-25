// 最小可用的 UVM 测试台：一个文件，从这里改起。标了 ★ 的地方，换成你自己电路的内容，其余基本不用动。
//   make template              200 笔随机数，全部通过
//   make template PLUS=+bug    电路故意丢掉进位，看它抓不抓得住
`timescale 1ns/1ps
`include "uvm_macros.svh"

// ★ 被测电路：每个时钟沿 y <= a + b，结果多一位
module add_reg (input logic clk, input logic [7:0] a, b, output logic [8:0] y);
    bit bug;
    initial bug = $test$plusargs("bug") != 0;
    always_ff @(posedge clk) y <= bug ? {1'b0, 8'(a + b)} : {1'b0, a} + {1'b0, b};
endmodule

// ★ 接口：电路的信号，和一个 clocking 块
interface dut_if (input logic clk);
    logic [7:0] a, b;
    logic [8:0] y;
    clocking cb @(posedge clk);
        default input #1step output #1;
        output a, b;
    endclocking
    clocking mon @(posedge clk);
        default input #1step;
        input a, b, y;
    endclocking
endinterface

package my_pkg;
    import uvm_pkg::*;

    class my_item extends uvm_sequence_item;             // ★ 一笔 transaction 里有什么
        `uvm_object_utils(my_item)
        rand bit [7:0] a, b;
        bit [8:0]      y;                                // monitor 填
        function new(string name = "my_item");
            super.new(name);
        endfunction
        virtual function string convert2string();
            return $sformatf("%0d + %0d = %0d", a, b, y);
        endfunction
    endclass

    class my_seq extends uvm_sequence #(my_item);        // 送什么、送多少
        `uvm_object_utils(my_seq)
        function new(string name = "my_seq");
            super.new(name);
        endfunction
        virtual task body();
            repeat (200) begin
                req = my_item::type_id::create("req");
                start_item(req);
                void'(req.randomize());
                finish_item(req);
            end
        endtask
    endclass

    class my_driver extends uvm_driver #(my_item);
        `uvm_component_utils(my_driver)
        virtual dut_if vif;
        function new(string name, uvm_component parent);
            super.new(name, parent);
        endfunction
        virtual function void build_phase(uvm_phase phase);
            if (!uvm_config_db #(virtual dut_if)::get(this, "", "vif", vif))
                `uvm_fatal("CFG", "没有拿到 vif")
        endfunction
        virtual task run_phase(uvm_phase phase);
            forever begin
                seq_item_port.get_next_item(req);
                vif.cb.a <= req.a;                       // ★ 一笔 transaction 怎样变成信号
                vif.cb.b <= req.b;
                @(vif.cb);
                seq_item_port.item_done();
            end
        endtask
    endclass

    class my_monitor extends uvm_monitor;
        `uvm_component_utils(my_monitor)
        virtual dut_if               vif;
        uvm_analysis_port #(my_item) ap;
        function new(string name, uvm_component parent);
            super.new(name, parent);
            ap = new("ap", this);
        endfunction
        virtual function void build_phase(uvm_phase phase);
            if (!uvm_config_db #(virtual dut_if)::get(this, "", "vif", vif))
                `uvm_fatal("CFG", "没有拿到 vif")
        endfunction
        virtual task run_phase(uvm_phase phase);
            my_item t;
            forever begin
                @(vif.mon);
                if (t != null) begin                     // ★ 信号怎样变回 transaction：晚一个周期
                    t.y = vif.mon.y;
                    ap.write(t);
                end
                t   = my_item::type_id::create("t");
                t.a = vif.mon.a;
                t.b = vif.mon.b;
            end
        endtask
    endclass

    class my_scoreboard extends uvm_subscriber #(my_item);
        `uvm_component_utils(my_scoreboard)
        int n = 0;
        function new(string name, uvm_component parent);
            super.new(name, parent);
        endfunction
        virtual function void write(my_item t);
            n++;
            if (int'(t.y) != int'(t.a) + int'(t.b))      // ★ 参考模型
                `uvm_error("SB", {t.convert2string(), "，算错了"})
        endfunction
        virtual function void check_phase(uvm_phase phase);
            if (n < 100) `uvm_error("SB", $sformatf("只检查了 %0d 笔", n))
        endfunction
    endclass

    class my_env extends uvm_env;                        // 电路大了，就把前三样收进一个 agent
        `uvm_component_utils(my_env)
        uvm_sequencer #(my_item) sqr;
        my_driver                drv;
        my_monitor               mon;
        my_scoreboard            sb;
        function new(string name, uvm_component parent);
            super.new(name, parent);
        endfunction
        virtual function void build_phase(uvm_phase phase);
            sqr = uvm_sequencer #(my_item)::type_id::create("sqr", this);
            drv = my_driver::type_id::create("drv", this);
            mon = my_monitor::type_id::create("mon", this);
            sb  = my_scoreboard::type_id::create("sb", this);
        endfunction
        virtual function void connect_phase(uvm_phase phase);
            drv.seq_item_port.connect(sqr.seq_item_export);
            mon.ap.connect(sb.analysis_export);
        endfunction
    endclass

    class my_test extends uvm_test;
        `uvm_component_utils(my_test)
        my_env env;
        function new(string name, uvm_component parent);
            super.new(name, parent);
        endfunction
        virtual function void build_phase(uvm_phase phase);
            uvm_report_server rs = uvm_report_server::get_server();
            rs.set_max_quit_count(3);                    // 数到 3 条错误就停，免得刷屏
            env = my_env::type_id::create("env", this);
        endfunction
        virtual task run_phase(uvm_phase phase);
            my_seq        s = my_seq::type_id::create("s");
            uvm_objection o = phase.get_objection();
            o.set_drain_time(this, 50ns);
            phase.raise_objection(this);
            s.start(env.sqr);
            phase.drop_objection(this);
        endtask
        virtual function void report_phase(uvm_phase phase);
            `uvm_info("TEST", $sformatf("检查了 %0d 笔", env.sb.n), UVM_LOW)
        endfunction
    endclass
endpackage

module top;
    import uvm_pkg::*;
    import my_pkg::*;

    logic clk = 1'b0;
    always #5 clk = ~clk;
    dut_if bus (.clk(clk));
    add_reg dut (.clk(clk), .a(bus.a), .b(bus.b), .y(bus.y));      // ★

    initial begin
        uvm_config_db #(virtual dut_if)::set(null, "*", "vif", bus);
        run_test("my_test");
    end

    final begin                                          // UVM 不会让退出码变成非 0，自己来
        uvm_report_server s;
        s = uvm_report_server::get_server();
        if (s.get_severity_count(UVM_ERROR) + s.get_severity_count(UVM_FATAL) != 0)
            $fatal(1, "FAIL  template");
        $display("PASS  template");
    end
endmodule

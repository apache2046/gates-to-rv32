// 练习 regs 的 testbench：先拿寄存器模型和规格表逐项核对，再用 UVM 自带的两段 sequence 去查电路。
`timescale 1ns/1ps
`include "uvm_macros.svh"
package ex_pkg;
    import uvm_pkg::*;
    import tmr_uvm_pkg::*;
    `include "regs.svh"

    class regs_test extends uvm_test;
        `uvm_component_utils(regs_test)
        bus_agent                     agt;
        tmr_adapter                   adp;
        uvm_reg_predictor #(bus_item) pred;
        pwm_regs                      regs;

        function new(string name, uvm_component parent);
            super.new(name, parent);
        endfunction

        virtual function void build_phase(uvm_phase phase);
            agt  = bus_agent::type_id::create("agt", this);
            pred = uvm_reg_predictor #(bus_item)::type_id::create("pred", this);
            adp  = tmr_adapter::type_id::create("adp");
            regs = pwm_regs::type_id::create("regs");
            regs.build();
            regs.reset();
        endfunction

        virtual function void connect_phase(uvm_phase phase);
            regs.default_map.set_sequencer(agt.sqr, adp);
            regs.default_map.set_auto_predict(0);
            pred.map     = regs.default_map;
            pred.adapter = adp;
            agt.mon.ap.connect(pred.bus_in);
        endfunction

        function void want_field(uvm_reg_addr_t offset, string rname, string fname, int size, int lsb, string access, uvm_reg_data_t rst, bit vol);
            uvm_reg       r = regs.default_map.get_reg_by_offset(offset);
            uvm_reg_field f;
            if (r == null) begin
                `uvm_error("EX", $sformatf("地址 %02h 上没有寄存器，应当是 %s", offset, rname))
                return;
            end
            if (r.get_name() != rname) `uvm_error("EX", $sformatf("地址 %02h 上的寄存器叫 %s，应当叫 %s", offset, r.get_name(), rname))
            f = r.get_field_by_name(fname);
            if (f == null) begin
                `uvm_error("EX", $sformatf("%s 里没有字段 %s", rname, fname))
                return;
            end
            if (f.get_n_bits() != size || f.get_lsb_pos() != lsb)
                `uvm_error("EX", $sformatf("%s.%s：从第 %0d 位起 %0d 位，应当从第 %0d 位起 %0d 位", rname, fname, f.get_lsb_pos(), f.get_n_bits(), lsb, size))
            if (f.get_access() != access)  `uvm_error("EX", $sformatf("%s.%s：访问方式是 %s，应为 %s", rname, fname, f.get_access(), access))
            if (f.get_reset() != rst)      `uvm_error("EX", $sformatf("%s.%s：复位值是 %h，应为 %h", rname, fname, f.get_reset(), rst))
            if (f.is_volatile() != vol)    `uvm_error("EX", $sformatf("%s.%s：硬件%s自己改动它，volatile 应为 %0d", rname, fname, vol ? "会" : "不会", vol))
        endfunction

        virtual task main_phase(uvm_phase phase);
            uvm_reg_hw_reset_seq s1 = uvm_reg_hw_reset_seq::type_id::create("s1");
            uvm_reg_bit_bash_seq s2 = uvm_reg_bit_bash_seq::type_id::create("s2");
            uvm_report_server    rs = uvm_report_server::get_server();
            want_field('h00, "ctrl",   "en",    1,  0, "RW",  0, 0);
            want_field('h00, "ctrl",   "inv",   1,  1, "RW",  0, 0);
            want_field('h04, "period", "value", 8,  0, "RW",  'hFF, 0);
            want_field('h08, "duty",   "value", 8,  0, "RW",  'h80, 0);
            want_field('h0C, "flags",  "wrap",  1,  0, "W1C", 0, 1);
            want_field('h10, "id",     "value", 32, 0, "RO",  'h5057_4D01, 0);
            if (rs.get_severity_count(UVM_ERROR) != 0) return;                   // 模型还不对，不必去查电路
            phase.raise_objection(this);
            s1.model = regs;  s1.start(null);
            s2.model = regs;  s2.start(null);
            #50;
            phase.drop_objection(this);
        endtask
    endclass
endpackage

module tb_regs;
    import uvm_pkg::*;
    import tmr_uvm_pkg::*;
    import ex_pkg::*;

    logic clk = 1'b0;
    always #5 clk = ~clk;
    tmr_if bus (.clk(clk));

    pwm dut (
        .clk(clk), .rst(bus.rst),
        .req_valid(bus.req_valid), .req_ready(bus.req_ready), .req_write(bus.req_write),
        .req_addr (bus.req_addr),  .req_wdata(bus.req_wdata),
        .rsp_valid(bus.rsp_valid), .rsp_rdata(bus.rsp_rdata), .irq(bus.irq)
    );

    initial begin
        uvm_config_db #(virtual tmr_if)::set(null, "uvm_test_top.agt.*", "vif", bus);
        run_test();
    end
    `include "verdict.svh"
endmodule

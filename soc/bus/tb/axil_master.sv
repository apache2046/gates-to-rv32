// 测试台用的 AXI4-Lite 主设备。五个通道各有一个任务，互不相干，可以用 fork 随便组合；还带着规矩检查器。
//   aw(地址)  w(数据, 哪几个字节)  b(响应码)      ar(地址)  r(数据, 响应码)
//   write(地址, 数据, 响应码)、read(地址, 数据, 响应码)：把一次完整的访问包在一起
//   stall：每个通道每个周期停顿的概率（百分之几）      shy = 1：看见 valid 才举 ready（规范允许）
`timescale 1ns/1ps
module axil_master #(
    parameter     NAME  = "从设备",
    parameter int LIMIT = 16                // 该给的响应，几个周期之内一定要来
) (
    input  logic        clk,
    input  logic        rst,
    output logic        awvalid,
    input  logic        awready,
    output logic [31:0] awaddr,
    output logic        wvalid,
    input  logic        wready,
    output logic [31:0] wdata,
    output logic [3:0]  wstrb,
    input  logic        bvalid,
    output logic        bready,
    input  logic [1:0]  bresp,
    output logic        arvalid,
    input  logic        arready,
    output logic [31:0] araddr,
    input  logic        rvalid,
    output logic        rready,
    input  logic [31:0] rdata,
    input  logic [1:0]  rresp
);
    initial begin
        {awvalid, wvalid, bready, arvalid, rready} = 5'd0;
        {awaddr, wdata, araddr, wstrb} = 100'd0;
    end

    // ── 盯着规矩 ──
    logic [2:0] m_bad;
    logic [5:0] s_bad;
    axil_rules #(.LIMIT(LIMIT)) rules (.*);
    string why;
    always @(posedge clk) if (!rst && {m_bad, s_bad} !== 9'd0) begin
        why = "有信号是 x";
        if (m_bad !== 3'd0)         why = "测试台自己犯规了";
        else if (s_bad[0] === 1'b1) why = "B 还没被取走，就撤了或者变了";
        else if (s_bad[1] === 1'b1) why = "R 还没被取走，就撤了或者变了";
        else if (s_bad[2] === 1'b1) why = "B 来得太早";
        else if (s_bad[3] === 1'b1) why = "R 来得太早";
        else if (s_bad[4] === 1'b1) why = "响应码是 EXOKAY";
        else if (s_bad[5] === 1'b1) why = "欠着的响应一直没有来";
        $display("FAIL  %s：%0d ns，%s", NAME, $time, why);
        $fatal(1, "违反了 AXI4-Lite 的规矩");
    end

    int   seed = 1, stall = 0;
    logic shy = 1'b0;
    function automatic int dice(input int n);
        dice = int'($unsigned($random(seed)) % n);
    endfunction
    task automatic gap();
        while (dice(100) < stall) @(negedge clk);
    endtask

    task automatic aw(input logic [31:0] a);
        gap();
        awvalid = 1'b1; awaddr = a;
        do @(posedge clk); while (!awready);
        @(negedge clk) awvalid = 1'b0;
    endtask
    task automatic w(input logic [31:0] d, input logic [3:0] s);
        gap();
        wvalid = 1'b1; wdata = d; wstrb = s;
        do @(posedge clk); while (!wready);
        @(negedge clk) wvalid = 1'b0;
    endtask
    task automatic ar(input logic [31:0] a);
        gap();
        arvalid = 1'b1; araddr = a;
        do @(posedge clk); while (!arready);
        @(negedge clk) arvalid = 1'b0;
    endtask
    task automatic b(output logic [1:0] code);
        logic hit;
        while (shy && !bvalid) @(negedge clk);
        do begin
            bready = (dice(100) >= stall);
            @(posedge clk) hit = bvalid && bready;
            code = bresp;
            @(negedge clk);
        end while (!hit);
        bready = 1'b0;
    endtask
    task automatic r(output logic [31:0] d, output logic [1:0] code);
        logic hit;
        while (shy && !rvalid) @(negedge clk);
        do begin
            rready = (dice(100) >= stall);
            @(posedge clk) hit = rvalid && rready;
            code = rresp; d = rdata;
            @(negedge clk);
        end while (!hit);
        rready = 1'b0;
    endtask
    task automatic write(input logic [31:0] a, input logic [31:0] d, output logic [1:0] code);
        fork aw(a); w(d, 4'hf); b(code); join
    endtask
    task automatic read(input logic [31:0] a, output logic [31:0] d, output logic [1:0] code);
        fork ar(a); r(d, code); join
    endtask
endmodule

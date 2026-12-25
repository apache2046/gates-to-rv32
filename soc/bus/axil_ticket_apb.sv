// 同一台取号机的另一种做法：AXI4-Lite → 桥 → APB 取号机。端口和 axil_ticket.sv 完全一样，所以那边的测试台可以原样拿来用
module axil_ticket (
    input  logic        clk,
    input  logic        rst,
    input  logic        awvalid,
    output logic        awready,
    input  logic [31:0] awaddr,
    input  logic        wvalid,
    output logic        wready,
    input  logic [31:0] wdata,
    input  logic [3:0]  wstrb,
    output logic        bvalid,
    input  logic        bready,
    output logic [1:0]  bresp,
    input  logic        arvalid,
    output logic        arready,
    input  logic [31:0] araddr,
    output logic        rvalid,
    input  logic        rready,
    output logic [31:0] rdata,
    output logic [1:0]  rresp
);
    logic        psel, penable, pwrite, pready, pslverr;
    logic [31:0] paddr, pwdata, prdata;
    logic [3:0]  pstrb;
    axil_apb                 u_bridge (.*);
    apb_ticket #(.WAIT(1))   u_ticket (.*);
endmodule

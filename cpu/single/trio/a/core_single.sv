// 神秘处理器 a：端口和 core_single 一模一样，里面只剩一张网表，名字全部打乱了。
// 其中有一处错误。先不要在网表里找，用测试把它逼出来
module core_single #(
    parameter logic [31:0] RESET_PC = 32'h0000_0000      // 网表里已经固定成 0
) (
    input  logic        clk,
    input  logic        rst,
    output logic [31:0] imem_addr,
    input  logic [31:0] imem_rdata,
    output logic [31:0] dmem_addr,
    output logic        dmem_re,
    output logic [31:0] dmem_wdata,
    output logic [3:0]  dmem_wstrb,
    input  logic [31:0] dmem_rdata,
    output logic        halt,
    output logic        illegal,
    output rv_pkg::retire_t ret
);
    trio_a u_net (.clk, .rst, .imem_addr, .imem_rdata, .dmem_addr, .dmem_re, .dmem_wdata, .dmem_wstrb,
                  .dmem_rdata, .halt, .illegal, .ret);
    trio_regs u_regs (.clk, .ret);
endmodule

// 照退休记录重建的寄存器，只给测试台在停机时读
module trio_regs (
    input logic            clk,
    input rv_pkg::retire_t ret
);
    logic [31:0] regs [32];
    always_ff @(posedge clk) if (ret.valid && ret.rd != 5'd0) regs[ret.rd] <= ret.rd_data;
endmodule

/* verilator lint_off UNOPTFLAT */   // 退休口打成了一根 346 位的线，Verilator 会以为它自己绕了一圈
module trio_a(clk, rst, imem_addr, imem_rdata, dmem_addr, dmem_re, dmem_wdata, dmem_wstrb, dmem_rdata, halt, illegal, ret);
  input clk;
  wire clk;
  input rst;
  wire rst;
  output [31:0] imem_addr;
  reg [31:0] imem_addr;
  input [31:0] imem_rdata;
  wire [31:0] imem_rdata;
  output [31:0] dmem_addr;
  wire [31:0] dmem_addr;
  output dmem_re;
  wire dmem_re;
  output [31:0] dmem_wdata;
  wire [31:0] dmem_wdata;
  output [3:0] dmem_wstrb;
  wire [3:0] dmem_wstrb;
  input [31:0] dmem_rdata;
  wire [31:0] dmem_rdata;
  output halt;
  wire halt;
  output illegal;
  wire illegal;
  output [345:0] ret;
  wire [345:0] ret;
  wire _000_;
  wire _001_;
  wire _002_;
  wire [31:0] _003_;
  wire _004_;
  wire _005_;
  wire _006_;
  wire [3:0] _007_;
  wire _008_;
  wire _009_;
  wire _010_;
  wire _011_;
  wire [31:0] _012_;
  wire [31:0] _013_;
  wire _014_;
  wire _015_;
  wire _016_;
  wire [31:0] _017_;
  wire _018_;
  wire _019_;
  wire _020_;
  wire _021_;
  wire _022_;
  wire _023_;
  wire [31:0] _024_;
  wire _025_;
  wire _026_;
  wire _027_;
  wire _028_;
  wire _029_;
  wire _030_;
  wire _031_;
  wire _032_;
  wire [31:0] _033_;
  wire [32:0] _034_;
  wire _035_;
  wire [31:0] _036_;
  wire [31:0] _037_;
  wire [31:0] _038_;
  wire [31:0] _039_;
  wire signed [31:0] _040_;
  wire [31:0] _041_;
  wire [31:0] _042_;
  wire _043_;
  wire _044_;
  wire _045_;
  wire _046_;
  wire _047_;
  wire _048_;
  wire _049_;
  wire _050_;
  wire _051_;
  wire _052_;
  wire _053_;
  wire _054_;
  wire _055_;
  wire _056_;
  wire _057_;
  wire _058_;
  wire _059_;
  wire _060_;
  wire _061_;
  wire _062_;
  wire _063_;
  wire _064_;
  wire _065_;
  wire _066_;
  wire _067_;
  wire _068_;
  wire _069_;
  wire _070_;
  wire _071_;
  wire [1:0] _072_;
  wire _073_;
  wire [3:0] _074_;
  wire _075_;
  wire _076_;
  wire _077_;
  wire _078_;
  wire _079_;
  wire _080_;
  wire _081_;
  wire [31:0] _082_;
  wire [3:0] _083_;
  wire [31:0] _084_;
  wire _085_;
  wire [31:0] _086_;
  wire [31:0] _087_;
  wire _088_;
  wire [31:0] _089_;
  wire _090_;
  wire [31:0] _091_;
  wire [31:0] alu_a;
  wire [31:0] alu_b;
  wire [31:0] alu_y;
  wire cond;
  wire [18:0] ctrl;
  wire eq;
  wire [31:0] imm;
  wire [31:0] load_data;
  wire lt;
  wire ltu;
  wire [31:0] pc_next;
  wire [31:0] pc_plus4;
  wire reg_we;
  wire [31:0] rs1_data;
  wire [31:0] rs2_data;
  wire [3:0] size;
  wire stop;
  wire store;
  wire take;
  wire [31:0] \u_alu.b_eff ;
  wire \u_alu.lt ;
  wire \u_alu.ltu ;
  wire [3:0] \u_alu.op ;
  wire \u_alu.sub ;
  wire [32:0] \u_alu.sum ;
  wire [31:0] \u_lsu.shifted ;
  wire [31:0] \u_regs.wdata ;
  reg [31:0] \u_regs.regs  [31:0];
  always @(posedge clk) begin
    if (_009_)
      \u_regs.regs [imem_rdata[11:7]] <= \u_regs.wdata ;
  end
  assign _091_ = \u_regs.regs [imem_rdata[24:20]];
  assign _089_ = \u_regs.regs [imem_rdata[19:15]];
  assign _001_ = ctrl[8:7] == 2'h1;
  assign \u_regs.wdata  = _001_ ? { load_data[31:8], \u_lsu.shifted [7:0] } : _003_;
  assign _002_ = ctrl[8:7] == 2'h2;
  assign _003_ = _002_ ? { pc_plus4[31:2], imem_addr[1:0] } : alu_y;
  assign halt = ctrl[1] && _004_;
  assign illegal = ctrl[0] && _004_;
  assign dmem_re = ctrl[6] && _000_;
  assign store = ctrl[5] && _000_;
  assign _000_ = ! stop;
  assign ret[345] = _004_ && _008_;
  assign _004_ = ! rst;
  assign _008_ = ! ctrl[0];
  assign ret[248:244] = ctrl[17] ? imem_rdata[19:15] : 5'h00;
  assign ret[243:212] = ctrl[17] ? rs1_data : 32'd0;
  assign ret[211:207] = ctrl[16] ? imem_rdata[24:20] : 5'h00;
  assign ret[206:175] = ctrl[16] ? rs2_data : 32'd0;
  assign ret[174:170] = reg_we ? imem_rdata[11:7] : 5'h00;
  assign _010_ = | imem_rdata[11:7];
  assign ret[169:138] = _009_ ? \u_regs.wdata  : 32'd0;
  assign _011_ = dmem_re || store;
  assign ret[137:106] = _011_ ? alu_y : 32'd0;
  assign ret[104:102] = dmem_re ? { size[2:1], 1'h1 } : 3'h0;
  assign ret[100:98] = store ? { size[2:1], 1'h1 } : 3'h0;
  assign ret[97:66] = dmem_re ? { _012_[31:8], \u_lsu.shifted [7:0] } : 32'd0;
  assign ret[65:34] = store ? { _013_[31:8], rs2_data[7:0] } : 32'd0;
  assign pc_plus4[31:2] = imem_addr[31:2] + 30'h00000001;
  assign _014_ = ctrl[1] || ctrl[0];
  assign stop = _014_ || rst;
  assign reg_we = ctrl[18] && _000_;
  assign _015_ = ctrl[15:14] == 2'h1;
  assign alu_a = _015_ ? imem_addr : _017_;
  assign _016_ = ctrl[15:14] == 2'h2;
  assign _017_ = _016_ ? 32'd0 : rs1_data;
  assign alu_b = _079_ ? rs2_data : { imem_rdata[31], imm[30:0] };
  assign eq = rs1_data == rs2_data;
  assign lt = $signed(rs1_data) < $signed(rs2_data);
  assign ltu = rs1_data < rs2_data;
  assign _018_ = ! eq;
  assign _019_ = ! lt;
  assign _020_ = ! ltu;
  assign _021_ = ctrl[4] && cond;
  assign take = ctrl[3] || _021_;
  assign pc_next = stop ? imem_addr : _024_;
  assign _022_ = alu_y[0] && _023_;
  assign _023_ = ! ctrl[2];
  assign _024_ = take ? { alu_y[31:1], _022_ } : { pc_plus4[31:2], imem_addr[1:0] };
  always @(posedge clk)
    if (rst) imem_addr <= 32'd0;
    else imem_addr <= pc_next;
  assign _012_[31:8] = \u_lsu.shifted [31:8] & { size[2], size[2], size[2], size[2], size[2], size[2], size[2], size[2], size[2], size[2], size[2], size[2], size[2], size[2], size[2], size[2:1], size[1], size[1], size[1], size[1], size[1], size[1], size[1] };
  assign _013_[31:8] = rs2_data[31:8] & { size[2], size[2], size[2], size[2], size[2], size[2], size[2], size[2], size[2], size[2], size[2], size[2], size[2], size[2], size[2], size[2:1], size[1], size[1], size[1], size[1], size[1], size[1], size[1] };
  assign ctrl[16] = | { _079_, ctrl[5:4] };
  assign _025_ = | { _075_, _077_, ctrl[4] };
  assign ctrl[17] = | { _078_, _079_, ctrl[6:4], ctrl[2] };
  assign _026_ = | { _075_, _076_, _077_ };
  assign _027_ = | { _081_, ctrl[2] };
  assign ctrl[3] = | { _077_, ctrl[2] };
  assign _028_ = | { _075_, _076_ };
  assign ctrl[18] = | { _075_, _076_, _077_, _078_, _079_, ctrl[6], ctrl[2] };
  assign _029_ = \u_alu.op  == 4'h8;
  assign _031_ = _029_ || _030_;
  assign \u_alu.sub  = _031_ || _032_;
  assign _033_ = ~ alu_b;
  assign \u_alu.b_eff  = \u_alu.sub  ? _033_ : alu_b;
  assign _034_ = { 1'h0, alu_a } + { 1'h0, \u_alu.b_eff  };
  assign \u_alu.sum  = _034_ + { 32'h00000000, \u_alu.sub  };
  assign \u_alu.ltu  = ~ \u_alu.sum [32];
  assign _035_ = alu_a[31] == alu_b[31];
  assign \u_alu.lt  = _035_ ? \u_alu.sum [31] : alu_a[31];
  assign _036_ = alu_a << alu_b[4:0];
  assign _037_ = alu_a ^ alu_b;
  assign _038_ = { alu_a[31], _039_[30:0] } >> alu_b[3:0];
  assign _039_[30:0] = alu_b[4] ? { alu_a[31], alu_a[31], alu_a[31], alu_a[31], alu_a[31], alu_a[31], alu_a[31], alu_a[31], alu_a[31], alu_a[31], alu_a[31], alu_a[31], alu_a[31], alu_a[31], alu_a[31], alu_a[31:16] } : alu_a[30:0];
  assign _040_ = $signed(alu_a) >>> alu_b[4:0];
  assign _041_ = alu_a | alu_b;
  assign _042_ = alu_a & alu_b;
  function [31:0] _166_;
    input [31:0] a;
    input [255:0] b;
    input [7:0] s;
    casez (s) // synopsys parallel_case
      8'b???????1:
        _166_ = b[31:0];
      8'b??????1?:
        _166_ = b[63:32];
      8'b?????1??:
        _166_ = b[95:64];
      8'b????1???:
        _166_ = b[127:96];
      8'b???1????:
        _166_ = b[159:128];
      8'b??1?????:
        _166_ = b[191:160];
      8'b?1??????:
        _166_ = b[223:192];
      8'b1???????:
        _166_ = b[255:224];
      default:
        _166_ = a;
    endcase
  endfunction
  assign alu_y = _166_(\u_alu.sum [31:0], { _036_, 31'h00000000, \u_alu.lt , 31'h00000000, \u_alu.ltu , _037_, _038_, _040_, _041_, _042_ }, { _048_, _030_, _032_, _047_, _046_, _045_, _044_, _043_ });
  assign _043_ = \u_alu.op  == 4'h7;
  assign _044_ = \u_alu.op  == 4'h6;
  assign _045_ = \u_alu.op  == 4'hd;
  assign _046_ = \u_alu.op  == 4'h5;
  assign _047_ = \u_alu.op  == 4'h4;
  assign _032_ = \u_alu.op  == 4'h3;
  assign _030_ = \u_alu.op  == 4'h2;
  assign _048_ = \u_alu.op  == 4'h1;
  assign _049_ = | imem_rdata[14:12];
  assign _050_ = imem_rdata == 32'd1048691;
  assign _051_ = _052_ && _057_;
  assign _053_ = imem_rdata[31:25] == 7'h20;
  assign _054_ = ! imem_rdata[14:12];
  assign _055_ = imem_rdata[14:12] == 3'h5;
  assign _056_ = _053_ && _058_;
  assign _057_ = ! _056_;
  assign _058_ = _054_ || _055_;
  assign _059_ = imem_rdata[14:12] == 3'h1;
  assign _060_ = _059_ || _055_;
  assign _061_ = _053_ && _055_;
  assign _062_ = _052_ && _063_;
  assign _063_ = ! _061_;
  assign _052_ = | imem_rdata[31:25];
  assign _064_ = imem_rdata[14:12] == 3'h3;
  assign _065_ = imem_rdata[14:12] == 3'h6;
  assign _066_ = imem_rdata[14:12] == 3'h7;
  assign _067_ = _064_ || _065_;
  assign _068_ = _067_ || _066_;
  assign _069_ = imem_rdata[14:12] > 3'h2;
  assign _070_ = imem_rdata[14:12] == 3'h2;
  assign _071_ = _070_ || _064_;
  assign _075_ = imem_rdata[6:0] == 7'h17;
  assign _076_ = imem_rdata[6:0] == 7'h37;
  assign ctrl[2] = imem_rdata[6:0] == 7'h67;
  assign _077_ = imem_rdata[6:0] == 7'h6f;
  assign ctrl[6] = imem_rdata[6:0] == 7'h03;
  assign _078_ = imem_rdata[6:0] == 7'h13;
  assign _079_ = imem_rdata[6:0] == 7'h33;
  assign _072_[0] = ~ _050_;
  assign _080_ = imem_rdata[6:0] == 7'h73;
  assign ctrl[4] = imem_rdata[6:0] == 7'h63;
  assign ctrl[5] = imem_rdata[6:0] == 7'h23;
  function [3:0] _209_;
    input [3:0] a;
    input [7:0] b;
    input [1:0] s;
    casez (s) // synopsys parallel_case
      2'b?1:
        _209_ = b[3:0];
      2'b1?:
        _209_ = b[7:4];
      default:
        _209_ = a;
    endcase
  endfunction
  assign \u_alu.op  = _209_(4'h0, { imem_rdata[30], imem_rdata[14:12], _074_[3], imem_rdata[14:12] }, { _079_, _078_ });
  function [1:0] _210_;
    input [1:0] a;
    input [3:0] b;
    input [1:0] s;
    casez (s) // synopsys parallel_case
      2'b?1:
        _210_ = b[1:0];
      2'b1?:
        _210_ = b[3:2];
      default:
        _210_ = a;
    endcase
  endfunction
  assign ctrl[15:14] = _210_(2'h0, 4'h6, { _025_, _076_ });
  assign ctrl[1] = _080_ & _050_;
  assign _073_ = _060_ & _062_;
  assign _074_[3] = _060_ & imem_rdata[30];
  assign _081_ = imem_rdata[6:0] == 7'h0f;
  function [0:0] _215_;
    input [0:0] a;
    input [7:0] b;
    input [7:0] s;
    casez (s) // synopsys parallel_case
      8'b???????1:
        _215_ = b[0:0];
      8'b??????1?:
        _215_ = b[1:1];
      8'b?????1??:
        _215_ = b[2:2];
      8'b????1???:
        _215_ = b[3:3];
      8'b???1????:
        _215_ = b[4:4];
      8'b??1?????:
        _215_ = b[5:5];
      8'b?1??????:
        _215_ = b[6:6];
      8'b1???????:
        _215_ = b[7:7];
      default:
        _215_ = a;
    endcase
  endfunction
  assign ctrl[0] = _215_(1'h1, { _072_[0], _049_, 1'h0, _071_, _069_, _068_, _073_, _051_ }, { _080_, _027_, _026_, ctrl[4], ctrl[5], ctrl[6], _078_, _079_ });
  function [1:0] _216_;
    input [1:0] a;
    input [3:0] b;
    input [1:0] s;
    casez (s) // synopsys parallel_case
      2'b?1:
        _216_ = b[1:0];
      2'b1?:
        _216_ = b[3:2];
      default:
        _216_ = a;
    endcase
  endfunction
  assign ctrl[8:7] = _216_(2'h0, 4'h9, { ctrl[3], ctrl[6] });
  function [30:0] _217_;
    input [30:0] a;
    input [123:0] b;
    input [3:0] s;
    casez (s) // synopsys parallel_case
      4'b???1:
        _217_ = b[30:0];
      4'b??1?:
        _217_ = b[61:31];
      4'b?1??:
        _217_ = b[92:62];
      4'b1???:
        _217_ = b[123:93];
      default:
        _217_ = a;
    endcase
  endfunction
  assign imm[30:0] = _217_({ imem_rdata[31], imem_rdata[31], imem_rdata[31], imem_rdata[31], imem_rdata[31], imem_rdata[31], imem_rdata[31], imem_rdata[31], imem_rdata[31], imem_rdata[31], imem_rdata[31], imem_rdata[31], imem_rdata[31], imem_rdata[31], imem_rdata[31], imem_rdata[31], imem_rdata[31], imem_rdata[31], imem_rdata[31], imem_rdata[31:20] }, { imem_rdata[30:12], 12'h000, imem_rdata[31], imem_rdata[31], imem_rdata[31], imem_rdata[31], imem_rdata[31], imem_rdata[31], imem_rdata[31], imem_rdata[31], imem_rdata[31], imem_rdata[31], imem_rdata[31], imem_rdata[19:12], imem_rdata[20], imem_rdata[30:21], 1'h0, imem_rdata[31], imem_rdata[31], imem_rdata[31], imem_rdata[31], imem_rdata[31], imem_rdata[31], imem_rdata[31], imem_rdata[31], imem_rdata[31], imem_rdata[31], imem_rdata[31], imem_rdata[31], imem_rdata[31], imem_rdata[31], imem_rdata[31], imem_rdata[31], imem_rdata[31], imem_rdata[31], imem_rdata[31], imem_rdata[7], imem_rdata[30:25], imem_rdata[11:8], 1'h0, imem_rdata[31], imem_rdata[31], imem_rdata[31], imem_rdata[31], imem_rdata[31], imem_rdata[31], imem_rdata[31], imem_rdata[31], imem_rdata[31], imem_rdata[31], imem_rdata[31], imem_rdata[31], imem_rdata[31], imem_rdata[31], imem_rdata[31], imem_rdata[31], imem_rdata[31], imem_rdata[31], imem_rdata[31], imem_rdata[31:25], imem_rdata[11:7] }, { _028_, _077_, ctrl[4], ctrl[5] });
  assign dmem_wdata[31:8] = _005_ ? { rs2_data[7:0], rs2_data[7:0], rs2_data[7:0] } : { _082_[31:16], rs2_data[15:8] };
  assign _082_[31:16] = _006_ ? rs2_data[15:0] : rs2_data[31:16];
  assign _005_ = ! imem_rdata[13:12];
  assign size[2:1] = _005_ ? 2'h0 : { _007_[2], 1'h1 };
  assign _006_ = imem_rdata[13:12] == 2'h1;
  assign _007_[2] = ~ _006_;
  assign _083_ = { size[2], size[2:1], 1'h1 } << alu_y[1:0];
  assign dmem_wstrb = store ? _083_ : 4'h0;
  assign \u_lsu.shifted  = dmem_rdata >> { alu_y[1:0], 3'h0 };
  assign load_data[31:8] = _054_ ? { \u_lsu.shifted [7], \u_lsu.shifted [7], \u_lsu.shifted [7], \u_lsu.shifted [7], \u_lsu.shifted [7], \u_lsu.shifted [7], \u_lsu.shifted [7], \u_lsu.shifted [7], \u_lsu.shifted [7], \u_lsu.shifted [7], \u_lsu.shifted [7], \u_lsu.shifted [7], \u_lsu.shifted [7], \u_lsu.shifted [7], \u_lsu.shifted [7], \u_lsu.shifted [7], \u_lsu.shifted [7], \u_lsu.shifted [7], \u_lsu.shifted [7], \u_lsu.shifted [7], \u_lsu.shifted [7], \u_lsu.shifted [7], \u_lsu.shifted [7], \u_lsu.shifted [7] } : _084_[31:8];
  assign _084_[31:8] = _059_ ? { \u_lsu.shifted [15], \u_lsu.shifted [15], \u_lsu.shifted [15], \u_lsu.shifted [15], \u_lsu.shifted [15], \u_lsu.shifted [15], \u_lsu.shifted [15], \u_lsu.shifted [15], \u_lsu.shifted [15], \u_lsu.shifted [15], \u_lsu.shifted [15], \u_lsu.shifted [15], \u_lsu.shifted [15], \u_lsu.shifted [15], \u_lsu.shifted [15], \u_lsu.shifted [15], \u_lsu.shifted [15:8] } : _086_[31:8];
  assign _085_ = imem_rdata[14:12] == 3'h4;
  assign _086_[31:8] = _085_ ? 24'h000000 : { _087_[31:16], \u_lsu.shifted [15:8] };
  assign _087_[31:16] = _055_ ? 16'h0000 : \u_lsu.shifted [31:16];
  assign _009_ = reg_we && _010_;
  assign _088_ = ! imem_rdata[19:15];
  assign rs1_data = _088_ ? 32'd0 : _089_;
  assign _090_ = ! imem_rdata[24:20];
  assign rs2_data = _090_ ? 32'd0 : _091_;
  function [0:0] _240_;
    input [0:0] a;
    input [4:0] b;
    input [4:0] s;
    casez (s) // synopsys parallel_case
      5'b????1:
        _240_ = b[0:0];
      5'b???1?:
        _240_ = b[1:1];
      5'b??1??:
        _240_ = b[2:2];
      5'b?1???:
        _240_ = b[3:3];
      5'b1????:
        _240_ = b[4:4];
      default:
        _240_ = a;
    endcase
  endfunction
  assign cond = _240_(_020_, { eq, _018_, lt, _019_, ltu }, { _054_, _059_, _085_, _055_, _065_ });
  assign _013_[7:0] = rs2_data[7:0];
  assign _012_[7:0] = \u_lsu.shifted [7:0];
  assign _084_[7:0] = \u_lsu.shifted [7:0];
  assign _086_[7:0] = \u_lsu.shifted [7:0];
  assign _087_[15:0] = \u_lsu.shifted [15:0];
  assign _039_[31] = alu_a[31];
  assign { _007_[3], _007_[1:0] } = { _007_[2], 2'h3 };
  assign _082_[15:0] = rs2_data[15:0];
  assign _072_[1] = _050_;
  assign { size[3], size[0] } = { size[2], 1'h1 };
  assign load_data[7:0] = \u_lsu.shifted [7:0];
  assign imm[31] = imem_rdata[31];
  assign ctrl[13:9] = { 1'hx, \u_alu.op  };
  assign _074_[2:0] = imem_rdata[14:12];
  assign pc_plus4[1:0] = imem_addr[1:0];
  assign { ret[344:249], ret[105], ret[101], ret[33:0] } = { imem_addr, imem_rdata, pc_next, ret[104], ret[100], 34'h000000000 };
  assign dmem_wdata[7:0] = rs2_data[7:0];
  assign dmem_addr = { alu_y[31:2], 2'h0 };
endmodule

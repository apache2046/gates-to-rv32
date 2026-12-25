`default_nettype none
`timescale 1ns / 1ps

/* 官方模板的测试台：只把被测的一格例化出来，输入由 test.py 驱动。改了两处：
   一是平时不记波形（一幅画四十二万个周期，文件太大），要看就用 make WAVES=1；
   二是 record = 1 时把每个周期的输出写进文件，由 test.py 事后检查。逐个周期从 Python 里读，要慢上百倍。 */
module tb ();

`ifdef DUMP
  initial begin
    $dumpfile("tb.fst");
    $dumpvars(0, tb);
    #1;
  end
`endif

  // Wire up the inputs and outputs:
  reg clk;
  reg rst_n;
  reg ena;
  reg [7:0] ui_in;
  reg [7:0] uio_in;
  wire [7:0] uo_out;
  wire [7:0] uio_out;
  wire [7:0] uio_oe;
`ifdef GL_TEST
  wire VPWR = 1'b1;
  wire VGND = 1'b0;
`endif

  integer fd;
  reg record = 0;
  always @(posedge record) fd = $fopen("frame.hex", "w");
  always @(negedge clk) if (record) $fwrite(fd, "%h\n", uo_out);
  always @(negedge record) $fclose(fd);

  tt_um_yourname_bounce user_project (

      // Include power ports for the Gate Level test:
`ifdef GL_TEST
      .VPWR(VPWR),
      .VGND(VGND),
`endif

      .ui_in  (ui_in),    // Dedicated inputs
      .uo_out (uo_out),   // Dedicated outputs
      .uio_in (uio_in),   // IOs: Input path
      .uio_out(uio_out),  // IOs: Output path
      .uio_oe (uio_oe),   // IOs: Enable path (active high: 0=input, 1=output)
      .ena    (ena),      // enable - goes high when design is selected
      .clk    (clk),      // clock
      .rst_n  (rst_n)     // not reset
  );

endmodule

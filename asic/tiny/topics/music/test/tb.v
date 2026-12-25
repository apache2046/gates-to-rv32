`default_nettype none
`timescale 1ns / 1ps

/* 只把被测的一格例化出来，输入由 test.py 驱动。record = 1 时，灯和声音每变一次，就把时刻写进文件，由 test.py 事后分析。 */
module tb ();

`ifdef DUMP
  initial begin
    $dumpfile("tb.fst");
    $dumpvars(0, tb);
    #1;
  end
`endif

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

  // 第几个时钟周期、声音、灯：只在变化的时候记一行
  integer fd, cyc = 0;
  reg record = 0;
  reg [1:0] was;
  always @(posedge record) begin
    fd = $fopen("edges.txt", "w");
    was = 2'bxx;
    cyc = 0;
  end
  always @(negedge record) $fclose(fd);
  always @(negedge clk) if (record) begin
    if ({uio_out[7], uo_out[0]} !== was) begin
      was = {uio_out[7], uo_out[0]};
      $fwrite(fd, "%0d %b %b\n", cyc, uio_out[7], uo_out[0]);
    end
    cyc = cyc + 1;
  end

  tt_um_yourname_music user_project (
`ifdef GL_TEST
      .VPWR(VPWR),
      .VGND(VGND),
`endif
      .ui_in  (ui_in),
      .uo_out (uo_out),
      .uio_in (uio_in),
      .uio_out(uio_out),
      .uio_oe (uio_oe),
      .ena    (ena),
      .clk    (clk),
      .rst_n  (rst_n)
  );

endmodule

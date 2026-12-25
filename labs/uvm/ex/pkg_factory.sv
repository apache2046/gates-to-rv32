// 把练习 factory 的文件包进一个 package
`timescale 1ns/1ps
`include "uvm_macros.svh"
package ex_pkg;
    import uvm_pkg::*;
    import fifo_uvm_pkg::*;
    `include "factory.svh"
endpackage

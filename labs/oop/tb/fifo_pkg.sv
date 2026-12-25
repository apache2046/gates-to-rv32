// 所有的类放进一个 package。次序就是依赖的次序：后面的用到前面的。
`timescale 1ns/1ps
package fifo_pkg;
    `include "txn.svh"
    `include "scene.svh"
    `include "generator.svh"
    `include "driver.svh"
    `include "coverage.svh"
    `include "monitor.svh"
    `include "scoreboard.svh"
    `include "env.svh"
    `include "tests.svh"
endpackage

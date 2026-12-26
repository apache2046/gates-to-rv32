# 有 SRAM 宏的芯片用的电源网格。先照 LibreLane 自带的那一份：标准单元的网格，加上内核外面的两圈环。
source $::env(SCRIPTS_DIR)/openroad/common/pdn_cfg.tcl

# 再给宏单独说一句怎么接。IHP 的 SRAM 宏，电源脚是一条条竖着的 Metal4（宏正放或者上下翻过来时）。
# 网格的竖条在 TopMetal1，也是竖的，平行的两条搭不上，所以中间铺一层横着的 Metal5，两头各用过孔接上。
define_pdn_grid -macro -name sram_ns -orient {R0 R180 MX MY} -starts_with POWER \
    -cells [lmap m [lsort -unique [lmap i [[ord::get_db_block] getInsts] {[$i getMaster] getName}]] {
        if { ![string match RM_IHPSG13_* $m] } { continue }
        set m
    }]
add_pdn_stripe  -grid sram_ns -layer Metal5 -width 2.81 -pitch 11.24 -offset 2.81 -spacing 2.81 -starts_with POWER
add_pdn_connect -grid sram_ns -layers "Metal4 Metal5"
add_pdn_connect -grid sram_ns -layers "Metal5 TopMetal1"

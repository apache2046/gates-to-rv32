# iss/ —— C++ 写的指令集模拟器（ISS）
#   make            编译出 build/iss 和给 Verilator 测试台链接的 build/libiss.a
#   make check      全部自测：指令测试、逐条对照类、反汇编表、和 Python 模拟器逐行比较……（TESTS=名字 只跑一项）
#   make speed      量一量每秒能执行多少条指令
#   make clean
# CXX=g++ 换编译器。只需要一个支持 C++17 的编译器，没有别的依赖。
ROOT     := $(abspath ..)
CXX      ?= c++
CXXFLAGS ?= -O2 -g
FLAGS    := -std=c++17 -Wall -Wextra $(CXXFLAGS)
# 别的目录的 Makefile 也会叫它编译，它们自己的 B=… 在这里不算数
override B := build
PY       ?= python3 -B
LIB_SRC  := hart.cpp rvc.cpp bus.cpp disasm.cpp lockstep.cpp
LIB_OBJ  := $(LIB_SRC:%.cpp=$(B)/%.o)

all: $(B)/iss $(B)/libiss.a

$(B)/%.o: %.cpp rv32.h lockstep.h Makefile
	@mkdir -p $(B)
	$(CXX) $(FLAGS) -c $< -o $@

$(B)/libiss.a: $(LIB_OBJ)
	@rm -f $@
	ar rcs $@ $^

$(B)/iss: $(B)/main.o $(B)/libiss.a
	$(CXX) $(FLAGS) $^ -o $@

$(B)/test_%: tests/test_%.cpp $(B)/libiss.a rv32.h lockstep.h
	$(CXX) $(FLAGS) -I. $< $(B)/libiss.a -o $@

check: all $(B)/test_lockstep $(B)/test_decode
	$(PY) tests/check.py $(TESTS)

speed: all $(B)/test_lockstep
	$(PY) tests/speed.py

clean:
	rm -rf $(B)

.PHONY: all check speed clean
.SECONDARY:

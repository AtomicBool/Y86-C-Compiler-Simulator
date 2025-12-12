# Y86 C Compiler & Simulator (Python Implementation)

[中文](#中文说明) | [English](#english-description)

---

<a name="中文说明"></a>

## 🇨🇳 中文说明

### 项目简介

这是一个基于 Python 实现的轻量级 **C语言编译器** 和 **Y86 架构模拟器**。它能够将 C 语言源代码编译成 Y86 汇编代码，转换成机器码，并在内置的模拟器上直接运行。

该项目实现了一个完整的工具链：

1. **Compiler**: 词法分析 (Lexer) -> 语法分析 (Parser) -> 代码生成 (Code Gen)。
2. **Assembler**: 将 Y86 汇编指令转换为机器码 (`.yo` 格式)。
3. **Simulator**: 一个指令级模拟器，执行机器码并输出结果。

### ✨ 核心功能

* **多数据类型支持**: 支持 `int`, `char`, `float`, `short`, `long`, `double` (底层统一映射为 64位整型或浮点数)。
* **控制流**: 支持 `if-else` 条件判断，`while` 和 `for` 循环。
* **函数调用**: 支持函数定义、参数传递（基于栈帧）、以及**递归函数**调用。
* **数组支持**: 支持一维数组的声明和索引访问。
* **算术与逻辑运算**: 加减乘除 (`+`, `-`, `*`, `/`) 及 浮点数运算，比较运算符 (`==`, `!=`, `<`, `>`, `<=`, `>=`)。
* **内置输出**: 实现了 `printf` 函数，支持格式化输出 (`%d`, `%c`, `%f`, `%lf`, `%ld` 等)。

### 🚀 快速开始

#### 环境要求

* Python 3.x

#### 运行代码

你可以通过标准输入 (stdin) 将 C 代码传递给编译器：

```bash
# 方式 1: 通过管道运行
cat hello.c | python3 ccompiler.py

# 方式 2: 交互式输入 (输入完成后按 Ctrl+D)
python3 ccompiler.py
```

#### 示例代码 (hello.c)

```c
// 递归计算斐波那契数列
int fib(int n) {
    if (n == 0) return 0;
    if (n == 1) return 1;
    return fib(n - 1) + fib(n - 2);
}

int main() {
    int i;
    printf("Fibonacci Sequence:\n");
    for (i = 0; i < 8; i = i + 1) {
        printf("Fib(%d) = %d\n", i, fib(i));
    }
    
    float pi = 3.14159;
    double r = 2.0;
    printf("Circle Area: %f\n", pi * r * r);
    
    return 0;
}
```

### 🛠️ 技术架构

#### 1. 内存布局

模拟器模拟了一个简单的内存空间：

* **代码区**: 从 `0x000` 开始。
* **全局数据区**: 从 `0x1000` 开始。
* **栈空间**: 栈底初始化为 `0x4000`，向低地址增长。
* **MMIO (内存映射输出)**:

  * `0x3000`: 写入整数 (`%d`)
  * `0x3008`: 写入字符 (`%c`)
  * `0x3010`: 写入浮点数 (`%f`)

#### 2. 寄存器使用约定 (Y86/x86-64 风格)

* `%rax`: 累加器，用于返回值和表达式计算结果。
* `%rsp`: 栈指针。
* `%rbp`: 基址指针（帧指针），用于访问局部变量和函数参数。
* `%r14`: 全局基址寄存器，固定初始化为 0，用于辅助全局寻址。
* `%rcx`, `%rbx`: 临时寄存器。

#### 3. 输出文件

程序运行后，会在当前目录下生成 `output` 文件夹：

* `output/output.ys`: 生成的 Y86 汇编代码。
* `output/output.yo`: 汇编后的机器码文件。

### ⚠️ 限制
* 不需要在程序前面调用 C语言标准库
* 不支持指针操作（`*ptr`）。
* 不支持结构体 (`struct`)。
* `for` 循环的更新语句不支持 `i++`，需使用 `i = i + 1`。
* 暂不支持标准输入 (`scanf`)。

---

<a name="english-description"></a>

## 🇺🇸 English Description

### Introduction

This project is a lightweight **C Language Compiler** and **Y86 Architecture Simulator** written in Python. It compiles a subset of C syntax into Y86 assembly, assembles it into machine code, and executes it within an integrated simulator.

It implements a full toolchain:

1. **Compiler**: Lexer -> Parser -> Y86 Assembly Generation.
2. **Assembler**: Y86 Assembly -> Machine Code (`.yo` format).
3. **Simulator**: An instruction-level simulator that executes the machine code.

### ✨ Features

* **Data Types**: Supports `int`, `char`, `float`, `short`, `long`, `double` (Mapped to 64-bit int/float internally).
* **Control Flow**: `if-else`, `while`, and `for` loops.
* **Functions**: Function definitions, parameter passing (stack-frame based), and **recursion**.
* **Arrays**: Basic support for 1D arrays.
* **Operations**: Arithmetic (`+`, `-`, `*`, `/`) including float ops, and comparisons.
* **I/O**: Built-in `printf` support via memory-mapped I/O (`%d`, `%c`, `%f` etc.).

### 🚀 Usage

#### Requirements

* Python 3.x

#### Running

Pass your C code to the compiler script via standard input:

```bash
# Method 1: Pipe a file
cat test.c | python3 ccompiler.py

# Method 2: Interactive input (Press Ctrl+D to EOF)
python3 ccompiler.py
```

### 🛠️ Technical Details

* **Stack Management**: Uses `%rbp` and `%rsp` to manage stack frames, allowing for nested and recursive function calls.
* **Memory Mapped Output**: The simulator intercepts writes to specific memory addresses (`0x3000` for int, `0x3008` for char, `0x3010` for float) to simulate `printf` behavior on the host console.
* **Register Convention**:

  * `%rax`: Return value / Accumulator.
  * `%rbp`: Frame Pointer.
  * `%rsp`: Stack Pointer (Initialized at `0x4000`).
  * `%r14`: Global Base (Constant 0).

### 📝 Output

The compilation process generates an `output` directory containing:

* `output.ys`: The generated human-readable Y86 assembly.
* `output.yo`: The assembled machine code (hex).

### Limitations
* No need to call the C language standard library before the program
* No support for pointers or structs.
* Increment operator `++` is not supported (use `i = i + 1`).
* No standard input functions (`scanf`).

---



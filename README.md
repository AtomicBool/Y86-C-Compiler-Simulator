# UBC CPSC121 - Y86 C Compiler (Python Implementation)


本项目改自复旦大学学生的课程lab, 但改为32bits指令集并适配了UBC CPSC121中的mult,div, rem, <<, >> 四运算  
然而，因为太复杂+硬件(内存写入)难动，float/printf以及多数据类型的支持被删除了  
同时，课程上用的电脑也需要改一改，手动实现下call/ret/push/pop指令  
cpsc121使用的电脑输出到终端需要写r14寄存器 编码是ASIIC 然后最高bit为1的时候停止 倒数第二bit是reset  
所以原项目中的r14被替换为了r13  

电路下载:  
https://github.com/AtomicBool/Y86-C-Compiler-Simulator/releases/download/v1.0/CPU_IO.circ

### 🛠️ 技术架构

#### 1. 内存布局

模拟器模拟了一个简单的内存空间：

* **代码区**: 从 `0x000` 开始。
* **全局数据区**: 从 `0x1000` 开始。
* **栈空间**: 栈底初始化为 `0x4000`，向低地址增长。

#### 2. 寄存器使用约定 (Y86/x86-64 风格)

* `%eax`: 累加器，用于返回值和表达式计算结果。
* `%esp`: 栈指针。
* `%ebp`: 基址指针（帧指针），用于访问局部变量和函数参数。
* `%r13`: 全局基址寄存器，固定初始化为 0，用于辅助全局寻址。
* `%ecx`, `%ebx`: 临时寄存器。

#### 3. 输出文件

程序运行后，会在当前目录下生成 `output` 文件夹：

* `output/output.ys`: 生成的 Y86 汇编代码。
* `output/output.yo`: 汇编后的机器码文件。

#### 4. print
dout char (assic letter)
= irmov char r14

dstop
= irmov $128 r14

dreset
= irmov $64 r14

### ⚠️ 限制
* 不需要在程序前面调用 C语言标准库
* 不支持指针操作（`*ptr`）。
* 不支持结构体 (`struct`)。
* `for` 循环的更新语句不支持 `i++`，需使用 `i = i + 1`。
* 暂不支持标准输入 (`scanf`)。
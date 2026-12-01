# CPSC121 的指令集 还没查清

## 特殊命令
nop  
1 0  
电路出奇意料的居然支持nop, valP在nop时候=1

halt  
0 0  

## Opl rA rB -> [6 iFn rA rB]
addl  
6 0 rA rB  
subl  
6 1 rA rB  
andl  
6 2 rA rB  
xorl  
6 3 rA rB

mull  
6 4 rA rB  
divl  
6 5 rA rB  
reml (余数)  
6 6 rA rB  
shiftl (<<)  
6 7 rA rB  
shiftr (>>)  
6 8 rA rB  

## mov
rrmovl rA rB (rA移动到rB)  
2 0 rA rB  
irmovl v rB (立即数)  
3 0 F(rA) rB v(也是valC)  

rmmovl rA, OFFSET(rB) [写入rA到Memory的rB的值+OFFSET地址]  
4 0 rA rB D(也是valC)  
执行时候计算 rB+D  
然后write=1写入sram, 参考circ的Memory部分注释  

mrmovl D(rB), rA [把Val@(rB+D)写入到rA]  
5 0 rA rB D  
会计算valE=valC(D)+valB(rB) 获得地址  
电路中memory部分 valE当作addr输出, 读取后写入dstE(rA)


## 手动实现的四个函数
pushl rA (把rA压入栈)
A 0 rA F

popl (弹栈存入rA)
B 0 rA f

call
8 0 DST(4bytes)

ret
9 0


## jxx 7 fn Dest (硬件实现在ALU/Branch/)
`*F 代表 *flag`
| 指令 | ifun | 跳转条件 |
|---|---:|---|
| jmp | 0 | unconditional |
| jle | 1 | ZF v (SF XOR OF) |
| jl | 2 | (SF XOR OF) |
| je | 3 | ZF |
| jne | 4 | ~ZF |
| jge | 5 | ~(SF XOR OF) |
| jg | 6 | ~jle的条件 |

## 手动实现函数的一些解释：

call/ret懒得学了 反正目测能用

> 这个表格是gpt生成的,  
> 只是用于理解call/ret/push/pop 和实际的电路明显在aluFn有出入 不清楚mem对不对的上

|控制信号|pushl|popl|call|ret
|---|---|---|---|---
|icode|A|B|8|9
|need_regids|1|1|0|0
|need_valC|0|0|1|0
|srcA|rA|RESP|RNONE|RESP
|srcB|RESP|RESP|RESP|RESP
|dstE|RESP|RESP|RESP|RESP
|dstM|RNONE|rA|RNONE|RNONE
|aluA|-4|4|-4|4
|aluB|valB|valB|valB|valB
|alufun|ADD|ADD|ADD|ADD
|mem_write|1|0|1|0
|mem_addr|valE|valA|valE|valA
|mem_data|valA|—|valP|—
| PC|valP|valP|valC|valM

### 个人读gpt的回复理解的push/pop的解释
依旧复用别的部分的电路, 常数4被传入拿来-或者+  
ESP的索引也是4  
学校给的电路里已经实现了对于压栈操作自动选择sub当iFn(ALU部分? 记不清了)  
push的时候写入valA(=rA, 被压的寄存器)  
到地址valE(esp-4); 即Memory[ESP] = Data  
dstE=valE 写新的esp到esp  

pop的时候读取 Data = Memory[ESP]
valA=valB=value@ESP, 其中一个拿来+4算新的esp 保存到dstE,
另一个拿来从sram(stack)读数据
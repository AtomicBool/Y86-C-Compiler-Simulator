import sys
import json
import re
import os
import struct

# Part 1: C语言编译器
class SimpleCompiler:
    def __init__(self):
        self.tokens = []
        self.pos = 0
        self.globals = {}       # 变量 {name: addr}
        self.functions = {}     # 函数表 {name: label}
        self.locals = {}        # 局部变量表 {name: offset_from_rbp}
        self.current_func = None 
        self.local_offset = 0   
        self.label_counter = 0
        self.asm_lines = []
        self.data_start = 0x1000 

    def error(self, msg):
        raise SyntaxError(f"Compiler Error [Pos {self.pos}]: {msg}")

    # Lexical
    def tokenize(self, code):
        """create separate regex first, then give a type with ?P<Group Name> """
        token_spec = [
            ('COMMENT', r'//.*'),
            ('KEYWORD', r'\b(int|void|if|else|return|while|for)\b'),
            ('ID',      r'[a-zA-Z_]\w*'), # must start with letter so we dont read it as a constant
            ('NUM',     r'\d+'),
            ('OP',      r'==|!=|<=|>=|[+\-*/=><]'),
            ('PUNCT',   r'[,{}();\[\]]'), 
            ('SKIP',    r'[ \t\n]+'), # space, tab, line break
        ]
        tok_regex = '|'.join('(?P<%s>%s)' % pair for pair in token_spec)
        for mo in re.finditer(tok_regex, code):
            kind = mo.lastgroup
            value = mo.group()
            if kind == 'SKIP' or kind == 'COMMENT': continue
            self.tokens.append((kind, value))
        self.tokens.append(('EOF', 'EOF')) # End of File

    def peek(self, offset=0): 
        if self.pos + offset >= len(self.tokens): return ('EOF', 'EOF')
        return self.tokens[self.pos + offset]
    
    def consume(self, kind=None, value=None):
        token = self.tokens[self.pos]
        if kind and token[0] != kind:
            self.error(f"Expected {kind}, got {token[0]} ({token[1]})")
        if value and token[1] != value:
            self.error(f"Expected {value}, got {token[1]}")
        self.pos += 1
        return token

    def emit(self, line): self.asm_lines.append(line)
    def new_label(self): self.label_counter += 1; return f"L{self.label_counter}"

    # 原代码中的多类型移除掉了
    def parse_type_specifier(self):
        if self.peek()[0] == 'KEYWORD' and self.peek()[1] in ['int', 'void']:
            return self.consume('KEYWORD')[1]
        return None

    # 语法分析
    def parse_program(self):
        self.emit(f"irmovl $0x4000, %esp")
        self.emit(f"irmovl $0x4000, %ebp")
        self.emit(f"irmovl $0, %r13")  # 全局变量的地址变量
        # 原本的活给了r13, r14是121那个y86机用来在终端打印的, 
        # 也初始化下
        self.emit(f"irmovl $0, %r14")  
        self.emit("call main") 
        self.emit("halt")

        while self.peek()[0] != 'EOF':
            # 预读判断：类型 ID ( -> 函数， 否则 -> 全局变量
            # 需要先尝试解析类型，看占用了几个 Token
            saved_pos = self.pos
            parsed_type = self.parse_type_specifier()
            if not parsed_type:
                break # EOF or Error

            # 检查接下来的 Token
            tk1 = self.peek(0) # ID
            tk2 = self.peek(1) # ( or = or ;
            
            # 回溯位置，因为 parse_function/parse_global_decl 会自己
            # 重新调 parse_type_specifier
            self.pos = saved_pos

            # 复用没回溯之前的两个token
            # 如果是 [类型 ID 左括号] 是函数, 否则[类型 ID ;或者=]是变量定义
            if tk1[0] == 'ID' and tk2[1] == '(':
                self.parse_function()
            else:
                self.parse_global_decl()

    def parse_global_decl(self):
        var_type = self.parse_type_specifier() 
        while True:
            name = self.consume('ID')[1]
            is_array = False
            array_size = 1

            # 如果是数组
            if self.peek()[1] == '[':
                self.consume('PUNCT', '[')
                array_size = int(self.consume('NUM')[1])
                self.consume('PUNCT', ']')
                is_array = True

            # 加入到全局变量表/更新
            self.globals[name] = {
                'addr': self.data_start,
                'type': var_type,
                'is_array': is_array
            }

            # 直接赋值
            if not is_array and self.peek()[1] == '=':
                self.consume('OP', '=')
                self.consume('NUM') # 简化全局初始化

            # 继续读取数组
            self.data_start += 4 * array_size
            if self.peek()[1] == ',': self.consume(); continue
            
            # Break
            else: break
        self.consume('PUNCT', ';')

    def parse_function(self):
        ret_type = self.parse_type_specifier()
        func_name = self.consume('ID')[1]
        self.current_func = func_name
        self.locals = {}
        self.local_offset = 0
        
        func_label = func_name
        self.functions[func_name] = func_label
        self.emit(f"\n# Function {func_name}")
        self.emit(f"{func_label}:")

        # 开始序列
        self.emit("pushl %ebp")
        self.emit("rrmovl %esp, %ebp")
        
        self.consume('PUNCT', '(')
        params = []
        if self.peek()[1] != ')':
            while True:
                ptype = self.parse_type_specifier()
                pname = self.consume('ID')[1]
                params.append({'name': pname, 'type': ptype})
                if self.peek()[1] == ',': self.consume()
                else: break
        self.consume('PUNCT', ')')

        # 局部EBP + 4B 旧的EBP + 4B return address,
        # 栈读低地址当索引
        for i, p in enumerate(params):
            self.locals[p['name']] = {
                'offset': 8 + i * 4,
                'type': p['type'],
                'is_param': True,
                'is_array': False
            }

        self.consume('PUNCT', '{')
        while self.peek()[1] != '}':
            self.parse_statement()
        self.consume('PUNCT', '}')

        # 退出序列
        # esp = ebp 取回ebp当esp
        # pop 旧的ebp, 同时esp+4 下一段栈空间
        # ret 返回
        self.emit(f"rrmovl %ebp, %esp")
        self.emit(f"popl %ebp")
        self.emit(f"ret")
        self.current_func = None

    def parse_statement(self):
        # 尝试解析类型，如果匹配成功则是变量声明
        saved_pos = self.pos
        if self.parse_type_specifier():
            self.pos = saved_pos # 回溯，交给 parse_local_decl 处理
            self.parse_local_decl()
            return
        self.pos = saved_pos # 回溯

        tk = self.peek()
        if tk[1] == 'if': self.parse_if()
        elif tk[1] == 'while': self.parse_while()
        elif tk[1] == 'for': self.parse_for()
        elif tk[1] == 'return':
            self.consume('KEYWORD', 'return')
            if self.peek()[1] != ';': self.parse_expr()
            self.consume('PUNCT', ';')
            self.emit(f"rrmovl %ebp, %esp")
            self.emit(f"popl %ebp")
            self.emit(f"ret")
        elif tk[0] == 'ID': 
            if self.peek(1)[1] == '(':
                self.parse_expr(); self.consume('PUNCT', ';')
            else:
                self.parse_assign()
        elif tk[1] == ';': self.consume()
        else: self.error(f"Unexpected token {tk}")

    def parse_local_decl(self):
        var_type = self.parse_type_specifier() 
        while True:
            name = self.consume('ID')[1]
            is_array = False
            array_size = 1
            if self.peek()[1] == '[':
                self.consume('PUNCT', '[')
                array_size = int(self.consume('NUM')[1])
                self.consume('PUNCT', ']')
                is_array = True
            
            self.local_offset -= (4 * array_size)
            self.locals[name] = {
                'offset': self.local_offset,
                'type': var_type,
                'is_array': is_array,
                'is_param': False
            }
            self.emit(f"irmovl ${4 * array_size}, %ecx")
            self.emit(f"subl %ecx, %esp")

            if not is_array and self.peek()[1] == '=':
                self.consume('OP', '=')
                self.parse_expr()
                off = self.locals[name]['offset']
                self.emit(f"rmmovl %eax, {off}(%ebp)")
            
            if self.peek()[1] == ',': self.consume(); continue
            else: break
        self.consume('PUNCT', ';')

    def parse_assign(self):
        self.parse_assign_expr()
        self.consume('PUNCT', ';')

    def parse_assign_expr(self):
        name = self.consume('ID')[1]
        var_info = None
        mode = 'global'
        
        if self.current_func and name in self.locals:
            var_info = self.locals[name]
            mode = 'local'
        elif name in self.globals:
            var_info = self.globals[name]
            mode = 'global'
        else:
            self.error(f"Undefined variable {name}")
            
        if self.peek()[1] == '[':
            self.consume('PUNCT', '[')
            self.parse_expr() 
            self.consume('PUNCT', ']')
            self.emit("irmovl $4, %ecx")
            self.emit("mull %ecx, %eax") 
            
            if mode == 'global':
                addr = var_info['addr']
                self.emit(f"irmovl ${addr}, %ecx")
                self.emit(f"addl %ecx, %eax") 
            else:
                off = var_info['offset']
                self.emit(f"rrmovl %ebp, %ecx")
                self.emit(f"irmovl ${off}, %edx")
                self.emit(f"addl %edx, %ecx") 
                self.emit(f"addl %ecx, %eax") 
            
            self.emit("pushl %eax") 
            self.consume('OP', '=')
            self.parse_expr()
            self.emit("popl %ebx")  
            self.emit("rmmovl %eax, 0(%ebx)")
        else:
            self.consume('OP', '=')
            self.parse_expr()
            if mode == 'global':
                self.emit(f"rmmovl %eax, {var_info['addr']}(%r13)")
            else:
                self.emit(f"rmmovl %eax, {var_info['offset']}(%ebp)")

    def parse_condition(self, label_false):
        type_lhs = self.parse_expr()
        self.emit("pushl %eax")     
        op = self.consume('OP')[1]
        type_rhs = self.parse_expr() 
        self.emit("popl %ecx")      
        
        self.emit("subl %eax, %ecx") 
             
        if op == '>':   self.emit(f"jle {label_false}")
        elif op == '<': self.emit(f"jge {label_false}")
        elif op == '==': self.emit(f"jne {label_false}")
        elif op == '!=': self.emit(f"je {label_false}")
        elif op == '>=': self.emit(f"jl {label_false}")
        elif op == '<=': self.emit(f"jg {label_false}")

    def parse_if(self):
        self.consume('KEYWORD', 'if'); self.consume('PUNCT', '(')
        l_else, l_end = self.new_label(), self.new_label()
        self.parse_condition(l_else)
        self.consume('PUNCT', ')'); self.consume('PUNCT', '{')
        while self.peek()[1] != '}': self.parse_statement()
        self.consume('PUNCT', '}')
        self.emit(f"jmp {l_end}"); self.emit(f"{l_else}:")
        if self.peek()[1] == 'else':
            self.consume('KEYWORD', 'else'); self.consume('PUNCT', '{')
            while self.peek()[1] != '}': self.parse_statement()
            self.consume('PUNCT', '}')
        self.emit(f"{l_end}:")

    def parse_while(self):
        self.consume('KEYWORD', 'while'); self.consume('PUNCT', '(')
        l_start, l_end = self.new_label(), self.new_label()
        self.emit(f"{l_start}:")
        self.parse_condition(l_end)
        self.consume('PUNCT', ')'); self.consume('PUNCT', '{')
        while self.peek()[1] != '}': self.parse_statement()
        self.consume('PUNCT', '}')
        self.emit(f"jmp {l_start}"); self.emit(f"{l_end}:")

    def parse_for(self):
        self.consume('KEYWORD', 'for'); self.consume('PUNCT', '(')
        
        # Init: 尝试解析类型声明，否则赋值
        saved_pos = self.pos
        if self.parse_type_specifier():
            self.pos = saved_pos
            self.parse_local_decl()
        elif self.peek()[0] == 'ID':
            self.parse_assign()
        else:
            self.consume('PUNCT', ';')
        
        l_start, l_end = self.new_label(), self.new_label()
        self.emit(f"{l_start}:")
        
        if self.peek()[1] != ';': self.parse_condition(l_end)
        self.consume('PUNCT', ';')
        
        update_start = self.pos
        paren_cnt = 0; scan = self.pos
        while True:
            t = self.tokens[scan]
            if t[1] == '(': paren_cnt += 1
            elif t[1] == ')':
                if paren_cnt == 0: break
                paren_cnt -= 1
            scan += 1
        update_end = scan
        self.pos = update_end 
        
        self.consume('PUNCT', ')'); self.consume('PUNCT', '{')
        while self.peek()[1] != '}': self.parse_statement()
        self.consume('PUNCT', '}')
        
        body_end = self.pos; self.pos = update_start
        if self.pos < update_end: 
            self.parse_assign_expr()
                
        self.pos = body_end
        self.emit(f"jmp {l_start}"); self.emit(f"{l_end}:")

    def parse_expr(self):
        type_lhs = self.parse_term()
        while self.peek()[1] in ['+', '-']:
            op = self.consume('OP')[1]
            self.emit("pushl %eax") 
            type_rhs = self.parse_term()
            self.emit("rrmovl %eax, %ebx") 
            self.emit("popl %eax")  
            
            if op == '+': self.emit("addl %ebx, %eax")
            elif op == '-': self.emit("subl %ebx, %eax")
            type_lhs = 'int'
        return type_lhs

    def parse_term(self):
        type_lhs = self.parse_factor()
        while self.peek()[1] in ['*', '/']:
            op = self.consume('OP')[1]
            self.emit("pushl %eax")
            type_rhs = self.parse_factor()
            self.emit("rrmovl %eax, %ebx")
            self.emit("popl %eax")
            
            if op == '*': self.emit("mull %ebx, %eax")
            elif op == '/': self.emit("divl %ebx, %eax")
            type_lhs = 'int'
        return type_lhs

    def parse_factor(self):
        tk = self.peek()
        ret_type = 'int'
        
        if tk[0] == 'ID' and self.peek(1)[1] == '(':
            return self.parse_func_call()
        elif tk[0] == 'NUM':
            val = self.consume('NUM')[1]
            self.emit(f"irmovl ${val}, %eax")
        elif tk[0] == 'ID':
            name = self.consume('ID')[1]
            var_info = None
            if self.current_func and name in self.locals:
                var_info = self.locals[name]
                off = var_info['offset']
                if self.peek()[1] == '[':
                    self.consume('PUNCT', '[')
                    self.parse_expr()
                    self.consume('PUNCT', ']')
                    self.emit("irmovl $4, %ecx") # 数组访问, 改为4因为32bits
                    self.emit("mull %ecx, %eax")
                    self.emit(f"rrmovl %ebp, %ecx")
                    self.emit(f"irmovl ${off}, %edx")
                    self.emit("addl %edx, %ecx") 
                    self.emit("addl %ecx, %eax") 
                    self.emit("mrmovl 0(%eax), %eax")
                else:
                    self.emit(f"mrmovl {off}(%ebp), %eax")
                ret_type = var_info['type']
            elif name in self.globals:
                var_info = self.globals[name]
                addr = var_info['addr']
                if self.peek()[1] == '[':
                    self.consume('PUNCT', '[')
                    self.parse_expr()
                    self.consume('PUNCT', ']')
                    self.emit("irmovl $4, %ecx")
                    self.emit("mull %ecx, %eax")
                    self.emit(f"irmovl ${addr}, %ecx")
                    self.emit("addq %ecx, %eax")
                    self.emit("mrmovl 0(%eax), %eax")
                else:
                    self.emit(f"mrmovl {addr}(%r13), %eax")
                ret_type = var_info['type']
            else:
                self.error(f"Undefined variable {name}")
                
        elif tk[1] == '(':
            self.consume('PUNCT', '(')
            ret_type = self.parse_expr()
            self.consume('PUNCT', ')')
        else: self.error(f"Expected expression, got {tk}")
        return ret_type

    def parse_func_call(self):
        name = self.consume('ID')[1]
        self.consume('PUNCT', '(')
        args = []
        if self.peek()[1] != ')':
            while True:
                args.append(True) 
                self.parse_expr() 
                self.emit("pushl %eax") 
                if self.peek()[1] == ',': self.consume()
                else: break
        self.consume('PUNCT', ')')
        
        if name not in self.functions:
            self.error(f"Undefined function {name}")
        self.emit(f"call {self.functions[name]}")
        
        if len(args) > 0:
            self.emit(f"irmovl ${len(args) * 8}, %ecx")
            self.emit(f"addl %ecx, %esp")
            
        return 'int' 

    def compile(self, code):
        self.tokenize(code)
        self.parse_program()
        return self.asm_lines

# Part 2: Assembler 
class Assembler:
    def __init__(self):
        self.labels = {}
        self.regs = {'%eax':0, '%ecx':1, '%edx':2, '%ebx':3, '%esp':4, '%ebp':5, 
                     '%esi':6, '%edi':7, '%r8':8, '%r9':9, '%r10':10, '%r11':11, 
                     '%r12':12, '%r13':13, '%r14':14}
    def assemble(self, lines):
        curr = 0; parsed = []
        for line in lines:
            # 把头和尾的空格删掉
            line: str = line.strip()
            # 跳过空行与注释
            if not line or line.startswith('#'): continue
            # 如果是FLAG则把地址加入到labels表
            if line.endswith(':'): self.labels[line[:-1]] = curr; continue
            # 参考test.ipynb #1
            parts = line.replace(',', ' ').split()

            instr = parts[0]; size = 1
            if instr in ['halt','nop','ret']: size=1
            elif instr in ['rrmovl','opl','addl','subl','andl','xorl','mull','divl',
                           'pushl','popl']: size=2
            elif instr in ['irmovl','rmmovl','mrmovl']: size=6
            elif instr.startswith('j') or instr=='call': size=5
            # 格式化为 (当前机器码地址-字节, 指令的参数(包括指令本身)，大小-字节)
            parsed.append({'addr': curr, 'parts': parts, 'size': size}); curr += size
        yo = ""
        for item in parsed:
            addr=item['addr']; parts=item['parts']; instr=parts[0]; h=""
            if instr=='halt': h="00"
            elif instr=='nop': h="10"
            elif instr=='ret': h="90"
            elif instr=='rrmovl': rA=self.regs[parts[1]]; rB=self.regs[parts[2]]; h=f"20{rA:x}{rB:x}"
            elif instr=='irmovl': 
                v_str=parts[1].replace('$','')
                val=int(v_str,0)
                rB=self.regs[parts[2]]; h=f"30f{rB:x}{val.to_bytes(4,'little').hex()}"
            # 这里修改 %r 为 (?:e|r) 因为32bit下是e** + r8-14
            elif instr=='rmmovl': rA=self.regs[parts[1]]; m=re.match(r'(-?\d*)\((%(?:e|r)\w+)\)',parts[2]); d=int(m.group(1)) if m.group(1) else 0; rB=self.regs[m.group(2)]; h=f"40{rA:x}{rB:x}{d.to_bytes(4,'little',signed=True).hex()}"
            elif instr=='mrmovl': m=re.match(r'(-?\d*)\((%(?:e|r)\w+)\)',parts[1]); d=int(m.group(1)) if m.group(1) else 0; rB=self.regs[m.group(2)]; rA=self.regs[parts[2]]; h=f"50{rA:x}{rB:x}{d.to_bytes(4,'little',signed=True).hex()}"
            elif instr in ['addl','subl','andl','xorl','mull','divl']: fns={'addl':0,'subl':1,'andl':2,'xorl':3,'mull':4,'divl':5}; rA=self.regs[parts[1]]; rB=self.regs[parts[2]]; h=f"6{fns[instr]:x}{rA:x}{rB:x}"
            elif instr.startswith('j'): fns={'jmp':0,'jle':1,'jl':2,'je':3,'jne':4,'jge':5,'jg':6}; dst=self.labels.get(parts[1],0); h=f"7{fns.get(instr,0):x}{dst.to_bytes(4,'little').hex()}"
            elif instr=='call': dst=self.labels.get(parts[1],0); h=f"80{dst.to_bytes(4,'little').hex()}"
            elif instr=='pushl': rA=self.regs[parts[1]]; h=f"a0{rA:x}f"
            elif instr=='popl': rA=self.regs[parts[1]]; h=f"b0{rA:x}f"
            if not h:
                raise ValueError(f"指令没有生成机器码: {parts}")
            yo += f"0x{addr:03x}: {h}\n"
        return yo

def main():
    with open("./program.c", "r", encoding="utf-8") as f:
        s = f.read().strip()
        # sim = Y86Simulator()
        try:
            c = SimpleCompiler()
            asm = c.compile(s)
            if not os.path.exists('output'): os.makedirs('output')
            with open('output/output.asm','w') as f: f.write('\n'.join(asm))
            a = Assembler();
            yo = a.assemble(asm)
            with open('output/output.raw','w') as f: f.write(yo)
            #sim.run(yo)
        except KeyboardInterrupt as e: print(e)
        #except Exception as e: print(json.dumps({"error":str(e)})); return
        #else: sim.run(s)
        #o = sim.get_out()
        #json.dump(o, sys.stdout, indent=2)
        #print("\n\nFinal_output：\n" + o['formatted_output'])

if __name__ == "__main__":
    main()
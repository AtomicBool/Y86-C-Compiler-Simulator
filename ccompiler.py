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
        self.globals = {}       # 全局变量 {name: addr}
        self.functions = {}     # 函数表 {name: label}
        self.locals = {}        # 当前函数局部变量 {name: offset_from_rbp}
        self.current_func = None 
        self.local_offset = 0   
        self.label_counter = 0
        self.asm_lines = []
        self.data_start = 0x1000 

    def error(self, msg):
        raise SyntaxError(f"Compiler Error [Pos {self.pos}]: {msg}")

    # 词法分析 
    def tokenize(self, code):
        token_spec = [
            ('COMMENT', r'//.*'),
            ('STRING',  r'"[^"]*"'),
            ('CHAR',    r"'[^']'"),
            ('FLOAT',   r'\d+\.\d+'),
            ('KEYWORD', r'\b(int|float|char|void|if|else|return|while|for|printf|short|long|double)\b'),
            ('ID',      r'[a-zA-Z_]\w*'),
            ('NUM',     r'\d+'),
            ('OP',      r'==|!=|<=|>=|[+\-*/=><]'),
            ('PUNCT',   r'[,{}();\[\]]'), 
            ('SKIP',    r'[ \t\n]+'),
        ]
        tok_regex = '|'.join('(?P<%s>%s)' % pair for pair in token_spec)
        for mo in re.finditer(tok_regex, code):
            kind = mo.lastgroup
            value = mo.group()
            if kind == 'SKIP' or kind == 'COMMENT': continue
            self.tokens.append((kind, value))
        self.tokens.append(('EOF', 'EOF'))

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

    # 处理 "long int", "short", "double", "long double" 等组合
    def parse_type_specifier(self):
        type_keywords = ['int', 'float', 'char', 'void', 'short', 'long', 'double']
        if self.peek()[0] != 'KEYWORD' or self.peek()[1] not in type_keywords:
            return None
        
        # 贪婪匹配所有连续的类型关键字
        raw_type = []
        while self.peek()[0] == 'KEYWORD' and self.peek()[1] in type_keywords:
            raw_type.append(self.consume('KEYWORD')[1])
        
        full_type = " ".join(raw_type)
        
        # 映射到内部类型 (int, float, char, void)
        if 'void' in full_type: return 'void'
        if 'double' in full_type: return 'float'  # Y86 sim float IS double (64-bit)
        if 'float' in full_type: return 'float'
        if 'char' in full_type: return 'char'     # char 保持用于 printf %c
        return 'int'  # short, long, long int, int -> 全部映射为 64-bit int

    # 语法分析
    def parse_program(self):
        self.emit(f"irmovq $0x4000, %rsp")
        self.emit(f"irmovq $0x4000, %rbp")
        self.emit(f"irmovq $0, %r14")  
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
            
            # 回溯位置，因为 parse_function/parse_global_decl 会自己调 parse_type_specifier
            self.pos = saved_pos
            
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
            if self.peek()[1] == '[':
                self.consume('PUNCT', '[')
                array_size = int(self.consume('NUM')[1])
                self.consume('PUNCT', ']')
                is_array = True
            
            self.globals[name] = {
                'addr': self.data_start,
                'type': var_type,
                'is_array': is_array
            }
            if not is_array and self.peek()[1] == '=':
                self.consume('OP', '=')
                self.consume('NUM') # 简化全局初始化
            
            self.data_start += 8 * array_size
            if self.peek()[1] == ',': self.consume(); continue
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
        
        self.emit("pushq %rbp")
        self.emit("rrmovq %rsp, %rbp")
        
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
        
        for i, p in enumerate(params):
            self.locals[p['name']] = {
                'offset': 16 + i * 8,
                'type': p['type'],
                'is_param': True,
                'is_array': False
            }

        self.consume('PUNCT', '{')
        while self.peek()[1] != '}':
            self.parse_statement()
        self.consume('PUNCT', '}')
        
        self.emit(f"rrmovq %rbp, %rsp")
        self.emit(f"popq %rbp")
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
        elif tk[1] == 'printf': self.parse_printf()
        elif tk[1] == 'return':
            self.consume('KEYWORD', 'return')
            if self.peek()[1] != ';': self.parse_expr()
            self.consume('PUNCT', ';')
            self.emit(f"rrmovq %rbp, %rsp")
            self.emit(f"popq %rbp")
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
            
            self.local_offset -= (8 * array_size)
            self.locals[name] = {
                'offset': self.local_offset,
                'type': var_type,
                'is_array': is_array,
                'is_param': False
            }
            self.emit(f"irmovq ${8 * array_size}, %rcx")
            self.emit(f"subq %rcx, %rsp")

            if not is_array and self.peek()[1] == '=':
                self.consume('OP', '=')
                self.parse_expr()
                off = self.locals[name]['offset']
                self.emit(f"rmmovq %rax, {off}(%rbp)")
            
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
            self.emit("irmovq $8, %rcx")
            self.emit("mulq %rcx, %rax") 
            
            if mode == 'global':
                addr = var_info['addr']
                self.emit(f"irmovq ${addr}, %rcx")
                self.emit(f"addq %rcx, %rax") 
            else:
                off = var_info['offset']
                self.emit(f"rrmovq %rbp, %rcx")
                self.emit(f"irmovq ${off}, %rdx")
                self.emit(f"addq %rdx, %rcx") 
                self.emit(f"addq %rcx, %rax") 
            
            self.emit("pushq %rax") 
            self.consume('OP', '=')
            self.parse_expr()
            self.emit("popq %rbx")  
            self.emit("rmmovq %rax, 0(%rbx)")
        else:
            self.consume('OP', '=')
            self.parse_expr()
            if mode == 'global':
                self.emit(f"rmmovq %rax, {var_info['addr']}(%r14)")
            else:
                self.emit(f"rmmovq %rax, {var_info['offset']}(%rbp)")

    def parse_condition(self, label_false):
        type_lhs = self.parse_expr()
        self.emit("pushq %rax")     
        op = self.consume('OP')[1]
        type_rhs = self.parse_expr() 
        self.emit("popq %rcx")      
        
        if type_lhs == 'float' or type_rhs == 'float': self.emit("fsubq %rax, %rcx")
        else: self.emit("subq %rax, %rcx") 
             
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

    def parse_printf(self):
        self.consume('KEYWORD', 'printf'); self.consume('PUNCT', '(')
        fmt_str = self.consume('STRING')[1][1:-1]
        
        ADDR_INT, ADDR_CHAR, ADDR_FLOAT = 0x3000, 0x3008, 0x3010
        i = 0
        while i < len(fmt_str):
            char = fmt_str[i]
            if char == '%' and i + 1 < len(fmt_str):
                # 简单的格式符跳过逻辑：跳过 l, h, L 等修饰符
                j = i + 1
                while j < len(fmt_str) and fmt_str[j] in ['l', 'h', 'L']:
                    j += 1
                
                if j < len(fmt_str):
                    spec = fmt_str[j]
                    if spec in ['d', 'c', 'f']:
                        self.consume('PUNCT', ',')
                        self.parse_expr() 
                        target = ADDR_INT
                        if spec == 'c': target = ADDR_CHAR
                        elif spec == 'f': target = ADDR_FLOAT
                        self.emit(f"rmmovq %rax, {target}(%r14)")
                        i = j + 1
                    else: i += 1 # Unknown specifier
                else: i += 1
            elif char == '\\' and i + 1 < len(fmt_str) and fmt_str[i+1] == 'n':
                self.emit(f"irmovq $10, %rax")
                self.emit(f"rmmovq %rax, {ADDR_CHAR}(%r14)")
                i += 2
            else:
                self.emit(f"irmovq ${ord(char)}, %rax")
                self.emit(f"rmmovq %rax, {ADDR_CHAR}(%r14)")
                i += 1
        self.consume('PUNCT', ')'); self.consume('PUNCT', ';')

    def parse_expr(self):
        type_lhs = self.parse_term()
        while self.peek()[1] in ['+', '-']:
            op = self.consume('OP')[1]
            self.emit("pushq %rax") 
            type_rhs = self.parse_term()
            self.emit("rrmovq %rax, %rbx") 
            self.emit("popq %rax")  
            
            if type_lhs == 'float' or type_rhs == 'float':
                if op == '+': self.emit("faddq %rbx, %rax")
                elif op == '-': self.emit("fsubq %rbx, %rax")
                type_lhs = 'float'
            else:
                if op == '+': self.emit("addq %rbx, %rax")
                elif op == '-': self.emit("subq %rbx, %rax")
                type_lhs = 'int'
        return type_lhs

    def parse_term(self):
        type_lhs = self.parse_factor()
        while self.peek()[1] in ['*', '/']:
            op = self.consume('OP')[1]
            self.emit("pushq %rax")
            type_rhs = self.parse_factor()
            self.emit("rrmovq %rax, %rbx")
            self.emit("popq %rax")
            
            if type_lhs == 'float' or type_rhs == 'float':
                if op == '*': self.emit("fmulq %rbx, %rax")
                elif op == '/': self.emit("fdivq %rbx, %rax")
                type_lhs = 'float'
            else:
                if op == '*': self.emit("mulq %rbx, %rax")
                elif op == '/': self.emit("divq %rbx, %rax")
                type_lhs = 'int'
        return type_lhs

    def parse_factor(self):
        tk = self.peek()
        ret_type = 'int'
        
        if tk[0] == 'ID' and self.peek(1)[1] == '(':
            return self.parse_func_call()
            
        elif tk[0] == 'NUM':
            val = self.consume('NUM')[1]
            self.emit(f"irmovq ${val}, %rax")
        elif tk[0] == 'FLOAT':
            val = self.consume('FLOAT')[1]
            self.emit(f"irmovq ${val}, %rax")
            ret_type = 'float'
        elif tk[0] == 'CHAR':
            val = self.consume('CHAR')[1][1]
            self.emit(f"irmovq ${ord(val)}, %rax")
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
                    self.emit("irmovq $8, %rcx")
                    self.emit("mulq %rcx, %rax")
                    self.emit(f"rrmovq %rbp, %rcx")
                    self.emit(f"irmovq ${off}, %rdx")
                    self.emit("addq %rdx, %rcx") 
                    self.emit("addq %rcx, %rax") 
                    self.emit("mrmovq 0(%rax), %rax")
                else:
                    self.emit(f"mrmovq {off}(%rbp), %rax")
                ret_type = var_info['type']
            elif name in self.globals:
                var_info = self.globals[name]
                addr = var_info['addr']
                if self.peek()[1] == '[':
                    self.consume('PUNCT', '[')
                    self.parse_expr()
                    self.consume('PUNCT', ']')
                    self.emit("irmovq $8, %rcx")
                    self.emit("mulq %rcx, %rax")
                    self.emit(f"irmovq ${addr}, %rcx")
                    self.emit("addq %rcx, %rax")
                    self.emit("mrmovq 0(%rax), %rax")
                else:
                    self.emit(f"mrmovq {addr}(%r14), %rax")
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
                self.emit("pushq %rax") 
                if self.peek()[1] == ',': self.consume()
                else: break
        self.consume('PUNCT', ')')
        
        if name not in self.functions:
            self.error(f"Undefined function {name}")
        self.emit(f"call {self.functions[name]}")
        
        if len(args) > 0:
            self.emit(f"irmovq ${len(args) * 8}, %rcx")
            self.emit(f"addq %rcx, %rsp")
            
        return 'int' 

    def compile(self, code):
        self.tokenize(code)
        self.parse_program()
        return self.asm_lines

# Part 2: Assembler 
class Assembler:
    def __init__(self):
        self.labels = {}
        self.regs = {'%rax':0, '%rcx':1, '%rdx':2, '%rbx':3, '%rsp':4, '%rbp':5, 
                     '%rsi':6, '%rdi':7, '%r8':8, '%r9':9, '%r10':10, '%r11':11, 
                     '%r12':12, '%r13':13, '%r14':14}
    def assemble(self, lines):
        curr = 0; parsed = []
        for line in lines:
            line = line.strip()
            if not line or line.startswith('#'): continue
            if line.endswith(':'): self.labels[line[:-1]] = curr; continue
            parts = line.replace(',', ' ').split()
            instr = parts[0]; size = 1
            if instr in ['halt','nop','ret']: size=1
            elif instr in ['rrmovq','opq','addq','subq','andq','xorq','mulq','divq',
                           'faddq','fsubq','fmulq','fdivq','pushq','popq']: size=2
            elif instr in ['irmovq','rmmovq','mrmovq']: size=10
            elif instr.startswith('j') or instr=='call': size=9
            parsed.append({'addr': curr, 'parts': parts, 'size': size}); curr += size
        yo = ""
        for item in parsed:
            addr=item['addr']; parts=item['parts']; instr=parts[0]; h=""
            if instr=='halt': h="00"
            elif instr=='nop': h="10"
            elif instr=='ret': h="90"
            elif instr=='rrmovq': rA=self.regs[parts[1]]; rB=self.regs[parts[2]]; h=f"20{rA:x}{rB:x}"
            elif instr=='irmovq': 
                v_str=parts[1].replace('$','')
                if '.' in v_str: val=struct.unpack('<Q', struct.pack('<d', float(v_str)))[0]
                else: val=int(v_str,0)
                rB=self.regs[parts[2]]; h=f"30f{rB:x}{val.to_bytes(8,'little').hex()}"
            elif instr=='rmmovq': rA=self.regs[parts[1]]; m=re.match(r'(-?\d*)\((%r\w+)\)',parts[2]); d=int(m.group(1)) if m.group(1) else 0; rB=self.regs[m.group(2)]; h=f"40{rA:x}{rB:x}{d.to_bytes(8,'little',signed=True).hex()}"
            elif instr=='mrmovq': m=re.match(r'(-?\d*)\((%r\w+)\)',parts[1]); d=int(m.group(1)) if m.group(1) else 0; rB=self.regs[m.group(2)]; rA=self.regs[parts[2]]; h=f"50{rA:x}{rB:x}{d.to_bytes(8,'little',signed=True).hex()}"
            elif instr in ['addq','subq','andq','xorq','mulq','divq']: fns={'addq':0,'subq':1,'andq':2,'xorq':3,'mulq':4,'divq':5}; rA=self.regs[parts[1]]; rB=self.regs[parts[2]]; h=f"6{fns[instr]:x}{rA:x}{rB:x}"
            elif instr in ['faddq','fsubq','fmulq','fdivq']: fns={'faddq':0,'fsubq':1,'fmulq':2,'fdivq':3}; rA=self.regs[parts[1]]; rB=self.regs[parts[2]]; h=f"c{fns[instr]:x}{rA:x}{rB:x}"
            elif instr.startswith('j'): fns={'jmp':0,'jle':1,'jl':2,'je':3,'jne':4,'jge':5,'jg':6}; dst=self.labels.get(parts[1],0); h=f"7{fns.get(instr,0):x}{dst.to_bytes(8,'little').hex()}"
            elif instr=='call': dst=self.labels.get(parts[1],0); h=f"80{dst.to_bytes(8,'little').hex()}"
            elif instr=='pushq': rA=self.regs[parts[1]]; h=f"a0{rA:x}f"
            elif instr=='popq': rA=self.regs[parts[1]]; h=f"b0{rA:x}f"
            yo += f"0x{addr:03x}: {h}\n"
        return yo


# Part 3: Simulator 
class Y86Simulator:
    def __init__(self):
        self.reg=[0]*15; self.PC=0; self.STAT=1; self.CC={'ZF':1,'SF':0,'OF':0}
        self.memory={}; self.output_log=[]; self.stdout=[]; self.formatted_output=""
        self.reg_names=['rax','rcx','rdx','rbx','rsp','rbp','rsi','rdi','r8','r9','r10','r11','r12','r13','r14']
    
    def to_signed(self, v): 
        v = v & 0xFFFFFFFFFFFFFFFF 
        return v - 0x10000000000000000 if v >= 0x8000000000000000 else v

    def get_reg(self, i): return self.reg[i]
    def set_reg(self, i, v): self.reg[i] = v & 0xFFFFFFFFFFFFFFFF
    
    def write_mem(self, a, v):
        if a==0x3000: 
            self.stdout.append(self.to_signed(v))
            self.formatted_output+=str(self.to_signed(v))
            return
        if a==0x3008: 
            self.formatted_output+=chr(v&0xFF)
            return
        if a==0x3010: 
            self.formatted_output+="{:.6f}".format(struct.unpack('<d',struct.pack('<Q',v&0xFFFFFFFFFFFFFFFF))[0])
            return
        for i in range(8): self.memory[a+i]=(v>>(i*8))&0xFF
        
    def read_mem(self, a):
        v=0
        for i in range(8): v|=(self.memory.get(a+i,0)<<(i*8))
        return v
        
    def fetch(self): v=self.memory.get(self.PC,0); self.PC+=1; return v
    
    def run(self, yo):
        for line in yo.strip().split('\n'):
            line=line.strip()
            if not line or line.startswith('#'): continue
            m=re.match(r'0x([0-9a-f]+):\s+([0-9a-f]+)',line)
            if m:
                addr=int(m.group(1),16); hx=m.group(2)
                for i in range(0,len(hx),2): self.memory[addr+i//2]=int(hx[i:i+2],16)
        
        step=0
        while self.STAT==1 and step<100000:
            pc=self.PC; b0=self.fetch(); ic,ifn=(b0>>4)&0xF,b0&0xF
            
            if ic==0: 
                self.STAT=2; self.PC=pc; self.log(pc); break
            elif ic==1: pass
            elif ic==2: 
                rAB=self.fetch(); rA=(rAB>>4)&0xF; rB=rAB&0xF; c=True
                if ifn==1: c=(self.CC['ZF']==1) or (self.CC['SF']!=self.CC['OF'])
                elif ifn==2: c=self.CC['SF']!=self.CC['OF']
                elif ifn==3: c=self.CC['ZF']==1
                elif ifn==4: c=self.CC['ZF']==0
                elif ifn==5: c=self.CC['SF']==self.CC['OF']
                elif ifn==6: c=(self.CC['ZF']==0) and (self.CC['SF']==self.CC['OF'])
                if c: self.set_reg(rB,self.get_reg(rA))
            elif ic==3: 
                rAB=self.fetch(); rB=rAB&0xF; v=0
                for i in range(8): v|=(self.fetch()<<(i*8))
                self.set_reg(rB,v)
            elif ic==4: 
                rAB=self.fetch(); rA=(rAB>>4)&0xF; rB=rAB&0xF; d=0
                for i in range(8): d|=(self.fetch()<<(i*8))
                self.write_mem(self.get_reg(rB)+self.to_signed(d), self.get_reg(rA))
            elif ic==5: 
                rAB=self.fetch(); rA=(rAB>>4)&0xF; rB=rAB&0xF; d=0
                for i in range(8): d|=(self.fetch()<<(i*8))
                self.set_reg(rA, self.read_mem(self.get_reg(rB)+self.to_signed(d)))
            elif ic==6: 
                rAB=self.fetch(); rA=(rAB>>4)&0xF; rB=rAB&0xF
                vA=self.to_signed(self.get_reg(rA)); vB=self.to_signed(self.get_reg(rB))
                res=0; ov=False
                if ifn==0: res=vA+vB; ov=((vA<0)==(vB<0))and((res<0)!=(vA<0))
                elif ifn==1: res=vB-vA; ov=((vB<0)!=(vA<0))and((res<0)!=(vB<0))
                elif ifn==2: res=vA&vB
                elif ifn==3: res=vA^vB
                elif ifn==4: res=vA*vB
                elif ifn==5: res=int(vB/vA) if vA!=0 else 0
                res=self.to_signed(res)
                self.CC['ZF']=1 if res==0 else 0; self.CC['SF']=1 if res<0 else 0; self.CC['OF']=1 if ov else 0
                self.set_reg(rB,res)
            elif ic==7: 
                d=0
                for i in range(8): d|=(self.fetch()<<(i*8))
                c=False
                if ifn==0: c=True
                elif ifn==1: c=(self.CC['ZF']==1) or (self.CC['SF']!=self.CC['OF'])
                elif ifn==2: c=self.CC['SF']!=self.CC['OF']
                elif ifn==3: c=self.CC['ZF']==1
                elif ifn==4: c=self.CC['ZF']==0
                elif ifn==5: c=self.CC['SF']==self.CC['OF']
                elif ifn==6: c=(self.CC['ZF']==0) and (self.CC['SF']==self.CC['OF'])
                if c: self.PC=d
            elif ic==8: # call
                d=0
                for i in range(8): d|=(self.fetch()<<(i*8))
                valP = self.PC
                self.set_reg(4, self.get_reg(4)-8) 
                self.write_mem(self.get_reg(4), valP) 
                self.PC = d
            elif ic==9: # ret
                self.PC = self.read_mem(self.get_reg(4))
                self.set_reg(4, self.get_reg(4)+8)
            elif ic==0xA: # pushq
                rA=(self.fetch()>>4)&0xF
                self.set_reg(4,self.get_reg(4)-8)
                self.write_mem(self.get_reg(4),self.get_reg(rA))
            elif ic==0xB: # popq
                rA=(self.fetch()>>4)&0xF
                self.set_reg(rA,self.read_mem(self.get_reg(4)))
                self.set_reg(4,self.get_reg(4)+8)
            elif ic==0xC: # Float Ops
                rAB=self.fetch(); rA=(rAB>>4)&0xF; rB=rAB&0xF
                try:
                    fA=struct.unpack('<d',struct.pack('<Q',self.get_reg(rA)))[0]
                    fB=struct.unpack('<d',struct.pack('<Q',self.get_reg(rB)))[0]
                    rf=0.0
                    if ifn==0: rf=fB+fA
                    elif ifn==1: rf=fB-fA
                    elif ifn==2: rf=fB*fA
                    elif ifn==3: rf=fB/fA if fA!=0 else 0.0
                    ri=struct.unpack('<Q',struct.pack('<d',rf))[0]
                    self.set_reg(rB,ri)
                    self.CC['ZF']=1 if rf==0 else 0; self.CC['SF']=1 if rf<0 else 0; self.CC['OF']=0
                except: self.STAT=3
            else: 
                self.STAT=3
            self.log(pc); step+=1
            
    def log(self, pc): self.output_log.append({"PC":pc,"REG":{n:self.to_signed(self.get_reg(i)) for i,n in enumerate(self.reg_names)},"STDOUT":self.stdout.copy()})
    def get_out(self): return {"logs":self.output_log,"final_stdout":self.stdout,"formatted_output":self.formatted_output}

def main():
    s = sys.stdin.read().strip()
    sim = Y86Simulator()
    if any(k in s for k in ['int ','float ','double','short','long','char ','printf','if(','for(']) and not s.startswith("0x"):
        try:
            c = SimpleCompiler(); asm = c.compile(s)
            if not os.path.exists('output'): os.makedirs('output')
            with open('output/output.ys','w') as f: f.write('\n'.join(asm))
            a = Assembler(); yo = a.assemble(asm)
            with open('output/output.yo','w') as f: f.write(yo)
            sim.run(yo)
        except Exception as e: print(json.dumps({"error":str(e)})); return
    else: sim.run(s)
    o = sim.get_out()
    json.dump(o, sys.stdout, indent=2)
    print("\n\nFinal_output：\n" + o['formatted_output'])

if __name__ == "__main__":
    main()
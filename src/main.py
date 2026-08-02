#!/usr/bin/env python3
"""fig-FORTH 79 REPL."""

import sys, os

try:
    from getch import getch
except ImportError:
    try:
        import msvcrt
        def getch():
            return msvcrt.getch().decode('utf-8', errors='ignore')
    except ImportError:
        print("Warning: Using input() fallback. Press Enter after typing.")
        def getch():
            c = sys.stdin.read(1)
            return None if c == '' else c

stack = []
return_stack = []
memory = {}

BASE_ADDR = 0
STATE_ADDR = 2
TOIN_ADDR = 4
BLK_ADDR = 6
CONTEXT_ADDR = 8
CURRENT_ADDR = 10
HERE_ADDR = 12
HLD_ADDR = 14
SCR_ADDR = 16
TIB_ADDR = 2048  # Terminal Input Buffer address

BLK_BUF_ADDR = 8192
BLOCK_FILE = 'data/blocks.fb'
NUM_BUF = 2
BUF_SIZE = 1024
buf_number = [0, 0]
buf_modified = [False, False]
buf_accessed = [0, 0]
buf_counter = 0
last_buf = -1

WORD_BUF = 64

tib = ""

# Internal execution tokens (negative to avoid collision with user xts)
XT_0BRANCH = -1
XT_BRANCH = -2
XT_DO = -3
XT_LOOP = -4
XT_PLOOP = -5
XT_I = -6
XT_J = -7
XT_LEAVE = -8
XT_DOTSTRING = -9
XT_EXIT = -10
XT_LITERAL = -11
XT_DOES = -12

INTERNAL_XTS = {
    XT_0BRANCH, XT_BRANCH, XT_DO, XT_LOOP, XT_PLOOP,
    XT_I, XT_J, XT_LEAVE, XT_DOTSTRING, XT_EXIT, XT_LITERAL, XT_DOES
}

user_words = {}
xt_to_word = {}
next_xt = 1
current_def = None
last_defined = None
last_created_word = None

BUILTIN_IMMEDIATE = {';', '[', 'IMMEDIATE',
                     'IF', 'ELSE', 'THEN', 'BEGIN', 'UNTIL', 'WHILE', 'REPEAT',
                     'DO', 'LOOP', '+LOOP', 'I', 'J', 'LEAVE', 'EXIT', 'DOES>',
                     '[COMPILE]', '."', 'LITERAL',
                     "'", '(', 'FORTH'}

BUILTIN_NAMES = [
    '!', '#', '#>', '#S', '(', '*', '*/', '*/MOD', '+', '+!', ',', '-',
    '-TRAILING', '.', '.S', '/', '/MOD', ':', ';', '<', '<#', '=', '>',
    '>IN', '>R', '?', '?DUP', '@', '[', ']', '0<', '0=', '0>',
    '1+', '1-', '2+', '2-', 'ABORT', 'ABS', 'AND', 'BASE', 'BLK', 'BYE',
    'C!', 'C@', 'CHAR', 'CMOVE', 'CONSTANT', 'CONTEXT', 'COUNT', 'CR',
    'CREATE', 'CURRENT', 'D+', 'D<', 'DECIMAL', 'DEPTH', 'DNEGATE',
    'DOES>', 'DROP', 'DUP', 'EMIT', 'EXECUTE', 'FILL', 'HERE', 'HEX',
    'HOLD', 'IMMEDIATE', 'KEY', 'MAX', 'MIN', 'MOD', 'MOVE', 'NEGATE',
    'NOT', 'OR', 'OVER', 'PAD', 'PICK', 'QUIT', 'R>', 'R@', 'ROLL',
    'ROT', 'SIGN', 'SPACE', 'SPACES', 'STATE', 'SWAP', 'TYPE', 'U*',
    'U.', 'U/', 'VARIABLE', 'VLIST', 'WORD', 'WORDS', 'XOR', 'U<',
    'IF', 'ELSE', 'THEN', 'BEGIN', 'UNTIL', 'WHILE', 'REPEAT',
    'DO', 'LOOP', '+LOOP', 'I', 'J', 'LEAVE',
    'COMPILE', '[COMPILE]', 'FORGET', 'DEFINITIONS',
     'BLOCK', 'BUFFER', 'EMPTY-BUFFERS', 'FLUSH', 'UPDATE', 'SAVE-BUFFERS',
     'LOAD', 'LIST', 'SCR', '79-STANDARD', 'THRU',
    '."', 'ALLOT', 'EXIT', 'LITERAL', 'QUERY', 'FORTH',
    "'", 'CONVERT', 'EXPECT', 'FIND', 'VOCABULARY', 'SEE',
    '2!', '2@', '2CONSTANT', '2DROP', '2DUP', '2OVER', '2ROT', '2SWAP',
     '2VARIABLE', 'D-', 'D.', 'D.R', 'D0=', 'D=', 'DABS', 'DMAX', 'DMIN', 'DU<',
]

# Words that are compile-only (C attribute in standard)
COMPILE_ONLY = {'>R', 'R>', 'R@', 'COMPILE', 'SIGN'}

exit_flag = False
do_stack = []
control_stack = []
context_vocab = 'FORTH'
current_vocab = 'FORTH'
vocab_words = {}

def assign_xt(name):
    global next_xt
    xt = next_xt
    next_xt += 1
    return xt

def init_builtins():
    global vocab_words, next_xt
    next_xt = 1
    for name in BUILTIN_NAMES:
        if name not in user_words:
            xt = assign_xt(name)
            user_words[name] = {
                'name': name, 'type': 'builtin',
                'immediate': name in BUILTIN_IMMEDIATE,
                'compile_only': name in COMPILE_ONLY,
                'xt': xt
            }
            xt_to_word[xt] = user_words[name]
    vocab_words['FORTH'] = set(name for name in BUILTIN_NAMES)

def init_sys():
    global stack, return_stack, memory, tib, user_words, current_def
    global last_defined, last_created_word, exit_flag, control_stack
    global buf_number, buf_modified, buf_accessed, buf_counter, last_buf
    global context_vocab, current_vocab, vocab_words, next_xt, do_stack
    global xt_to_word
    stack.clear()
    return_stack.clear()
    memory.clear()
    memory[BASE_ADDR] = 10
    memory[STATE_ADDR] = 0
    memory[TOIN_ADDR] = 0
    memory[BLK_ADDR] = 0
    memory[CONTEXT_ADDR] = 0
    memory[CURRENT_ADDR] = 0
    memory[HERE_ADDR] = 1024
    memory[SCR_ADDR] = 0
    memory[TIB_ADDR] = 0  # Initialize TIB
    tib = ""
    user_words.clear()
    xt_to_word.clear()
    next_xt = 1
    init_builtins()
    current_def = None
    last_defined = None
    last_created_word = None
    exit_flag = False
    control_stack.clear()
    do_stack.clear()
    context_vocab = 'FORTH'
    current_vocab = 'FORTH'
    vocab_words.clear()
    vocab_words['FORTH'] = set(n for n in BUILTIN_NAMES)
    buf_number[:] = [0, 0]
    buf_modified[:] = [False, False]
    buf_accessed[:] = [0, 0]
    buf_counter = 0
    last_buf = -1

init_sys()

def check(n, s):
    if len(s) < n:
        raise RuntimeError("Stack underflow")

def err(msg):
    #print()
    #print(f"Error: {msg} ?", file=sys.stderr)
    sys.stderr.write(f"\nError: {msg} ?\n")
    #print(" ?", end='')  # Add the ? Let's stay retro!
    return False

def u16(n):
    return n & 0xFFFF

def s16(n):
    n = n & 0xFFFF
    return n - 0x10000 if n >= 0x8000 else n

def d_from_stack(stack):
    high = stack.pop()
    low = stack.pop()
    d = ((high & 0xFFFF) << 16) | (low & 0xFFFF)
    return d - 0x100000000 if d >= 0x80000000 else d

def d_to_stack(stack, d):
    d = d & 0xFFFFFFFF
    low = s16(d & 0xFFFF)
    high = s16((d >> 16) & 0xFFFF)
    stack.append(low)
    stack.append(high)

def to_base_str_unsigned(val, base):
    if val == 0:
        return "0"
    digits = []
    while val:
        d = val % base
        digits.append(chr(ord('0') + d) if d < 10 else chr(ord('A') + d - 10))
        val //= base
    return ''.join(reversed(digits))

def is_word_visible(name):
    global context_vocab, vocab_words
    if name in vocab_words.get(context_vocab, set()):
        return True
    if context_vocab != 'FORTH' and name in vocab_words.get('FORTH', set()):
        return True
    entry = user_words.get(name)
    if entry and entry.get('type') == 'vocabulary':
        return True
    return False

def get_word_xt(name):
    entry = user_words.get(name)
    return entry['xt'] if entry else None

def name_to_xt(name):
    return get_word_xt(name)

def xt_to_name(xt):
    entry = xt_to_word.get(xt)
    return entry['name'] if entry else None

def parse_number(token, base):
    if not token:
        return None
    negative = False
    s = token
    if s[0] == '-':
        negative = True
        s = s[1:]
        if not s:
            return None
    val = 0
    for ch in s.upper():
        digit = ord(ch)
        if ord('0') <= digit <= ord('9'):
            d = digit - ord('0')
        elif ord('A') <= digit <= ord('Z'):
            d = digit - ord('A') + 10
        else:
            return None
        if d >= base:
            return None
        val = val * base + d
    return -val if negative else val

def read_block(n, addr):
    offset = n * BUF_SIZE
    try:
        with open(BLOCK_FILE, 'rb') as f:
            f.seek(offset)
            data = f.read(BUF_SIZE)
            for i in range(BUF_SIZE):
                b = data[i] if i < len(data) else 0x20
                memory[addr + i] = b if b != 0 else 0x20
    except (FileNotFoundError, IOError):
        for i in range(BUF_SIZE):
            memory[addr + i] = 0x20

def write_block(n, addr):
    offset = n * BUF_SIZE
    try:
        with open(BLOCK_FILE, 'r+b') as f:
            f.seek(offset)
            data = bytes(memory.get(addr + i, 0x20) & 0xFF for i in range(BUF_SIZE))
            f.write(data)
    except FileNotFoundError:
        with open(BLOCK_FILE, 'wb') as f:
            f.truncate(n * BUF_SIZE)
            f.seek(offset)
            data = bytes(memory.get(addr + i, 0x20) & 0xFF for i in range(BUF_SIZE))
            f.write(data)
    except IOError as e:
        print()
        err(f"Block I/O error: {e}")

def do_block(n):
    global buf_counter, last_buf
    for i in range(NUM_BUF):
        if buf_number[i] == n:
            buf_accessed[i] = buf_counter
            buf_counter += 1
            last_buf = i
            return BLK_BUF_ADDR + i * BUF_SIZE
    idx = 0
    min_acc = buf_accessed[0]
    for i in range(1, NUM_BUF):
        if buf_accessed[i] < min_acc:
            min_acc = buf_accessed[i]
            idx = i
    if buf_modified[idx] and buf_number[idx] > 0:
        write_block(buf_number[idx], BLK_BUF_ADDR + idx * BUF_SIZE)
    read_block(n, BLK_BUF_ADDR + idx * BUF_SIZE)
    buf_number[idx] = n
    buf_modified[idx] = False
    buf_accessed[idx] = buf_counter
    buf_counter += 1
    last_buf = idx
    return BLK_BUF_ADDR + idx * BUF_SIZE

def do_buffer(n):
    global buf_counter, last_buf
    for i in range(NUM_BUF):
        if buf_number[i] == n:
            buf_accessed[i] = buf_counter
            buf_counter += 1
            last_buf = i
            return BLK_BUF_ADDR + i * BUF_SIZE
    idx = 0
    min_acc = buf_accessed[0]
    for i in range(1, NUM_BUF):
        if buf_accessed[i] < min_acc:
            min_acc = buf_accessed[i]
            idx = i
    if buf_modified[idx] and buf_number[idx] > 0:
        write_block(buf_number[idx], BLK_BUF_ADDR + idx * BUF_SIZE)
    buf_number[idx] = n
    buf_modified[idx] = False
    buf_accessed[idx] = buf_counter
    buf_counter += 1
    last_buf = idx
    return BLK_BUF_ADDR + idx * BUF_SIZE

def query():
    global tib
    chars = []
    print("> ", end='', flush=True)
    count = 0
    while count < 80:
        c = getch()
        if c is None:
            break
        if isinstance(c, bytes):
            if c == b'':
                continue
            c = c.decode('utf-8', errors='ignore')
        if c == '\r' or c == '\n':
            break
        elif c == '\x08' or c == '\x7f':
            if chars:
                chars.pop()
                sys.stdout.write('\b \b')
                sys.stdout.flush()
        elif 32 <= ord(c) <= 126:
            chars.append(c)
            sys.stdout.write(c)
            sys.stdout.flush()
    tib = ''.join(chars)
    # Store TIB in memory at TIB_ADDR
    for i, ch in enumerate(tib):
        memory[TIB_ADDR + i] = ord(ch) & 0xFF
    memory[TIB_ADDR + len(tib)] = 0  # Null terminate
    memory[TOIN_ADDR] = 0

def next_word():
    global tib
    to_in = memory.get(TOIN_ADDR, 0)
    while to_in < len(tib) and tib[to_in] == ' ':
        to_in += 1
    if to_in >= len(tib):
        memory[TOIN_ADDR] = to_in
        return None
    start = to_in
    while to_in < len(tib) and tib[to_in] != ' ':
        to_in += 1
    word = tib[start:to_in]
    memory[TOIN_ADDR] = to_in
    return word

def decompile_body(body):
    i = 0
    while i < len(body):
        tok = body[i]
        if tok == XT_EXIT:
            break
        if tok == XT_LITERAL:
            i += 1
            sys.stdout.write(f" {body[i]}")
            i += 1
            continue
        if tok == XT_DOTSTRING:
            i += 1
            sys.stdout.write(' ." ')
            while i < len(body) and body[i] != 0:
                sys.stdout.write(chr(body[i]))
                i += 1
            sys.stdout.write('"')
            i += 1
            continue
        if tok == XT_0BRANCH:
            sys.stdout.write(" 0BRANCH")
            i += 2
            continue
        if tok == XT_BRANCH:
            sys.stdout.write(" BRANCH")
            i += 2
            continue
        if tok == XT_DO:
            sys.stdout.write(" DO")
        elif tok == XT_LOOP:
            sys.stdout.write(" LOOP")
            i += 2
            continue
        elif tok == XT_PLOOP:
            sys.stdout.write(" +LOOP")
            i += 2
            continue
        elif tok == XT_I:
            sys.stdout.write(" I")
        elif tok == XT_J:
            sys.stdout.write(" J")
        elif tok == XT_LEAVE:
            sys.stdout.write(" LEAVE")
        elif tok == XT_DOES:
            sys.stdout.write(" DOES>")
        else:
            if tok in xt_to_word:
                sys.stdout.write(f" {xt_to_word[tok]['name']}")
            else:
                sys.stdout.write(f" {tok}")
        i += 1

def exec_body(body):
    global last_created_word, current_def, memory, exit_flag
    i = 0
    while i < len(body):
        tok = body[i]
        if tok == XT_DOES:
            does_body = body[i+1:]
            if last_created_word and last_created_word in user_words:
                user_words[last_created_word]['does_body'] = does_body
            break
        if tok == XT_0BRANCH:
            if len(stack) < 1:
                return err("Stack underflow")
            flag = stack.pop()
            offset = body[i+1]
            i += offset if flag == 0 else 2
            continue
        if tok == XT_BRANCH:
            offset = body[i+1]
            i += offset
            continue
        if tok == XT_DO:
            if len(stack) < 2:
                return err("Stack underflow")
            index = stack.pop()
            limit = stack.pop()
            return_stack.append(limit)
            return_stack.append(index)
            i += 1
            continue
        if tok == XT_LOOP:
            if len(return_stack) < 2:
                return err("LOOP: return stack underflow")
            index = return_stack.pop()
            limit = return_stack.pop()
            index += 1
            if index >= limit:
                i += 2
            else:
                return_stack.append(limit)
                return_stack.append(index)
                i += body[i+1]
            continue
        if tok == XT_PLOOP:
            if len(stack) < 1:
                return err("Stack underflow")
            n = stack.pop()
            if len(return_stack) < 2:
                return err("+LOOP: return stack underflow")
            index = return_stack.pop()
            limit = return_stack.pop()
            index += n
            if (n >= 0 and index >= limit) or (n < 0 and index <= limit):
                i += 2
            else:
                return_stack.append(limit)
                return_stack.append(index)
                i += body[i+1]
            continue
        if tok == XT_I:
            if len(return_stack) < 1:
                print()
                err("I: return stack underflow")
                return False
            stack.append(return_stack[-1])
            i += 1
            continue
        if tok == XT_J:
            if len(return_stack) < 3:
                print()
                err("J: return stack underflow")
                return False
            stack.append(return_stack[-3])
            i += 1
            continue
        if tok == XT_LEAVE:
            if len(return_stack) < 2:
                print()
                err("LEAVE: return stack underflow")
                return False
            limit = return_stack.pop()
            return_stack.pop()
            return_stack.append(limit)
            return_stack.append(limit)
            i += 1
            continue
        if tok == XT_DOTSTRING:
            j = i + 1
            while j < len(body) and body[j] != 0:
                sys.stdout.write(chr(body[j]))
                j += 1
            sys.stdout.flush()
            i = j + 1
            continue
        if tok == XT_EXIT:
            break
        if tok == XT_LITERAL:
            stack.append(body[i+1])
            i += 2
            continue
        compile_xt = user_words.get('COMPILE', {}).get('xt')
        if tok == compile_xt:
            if current_def is None:
                print()
                err("COMPILE: not in a definition")
                return False
            if memory.get(STATE_ADDR, 0) == 0:
                print()
                err("COMPILE: not in compile mode")
                return False
            current_def['body'].append(body[i+1])
            i += 2
            continue
        if tok in xt_to_word:
            if not exec_xt(tok):
                return False
            i += 1
        else:
            stack.append(tok)
            i += 1
    return True

def exec_xt(xt):
    global context_vocab, current_vocab, last_created_word, last_defined, current_def
    global do_stack, control_stack, memory, exit_flag
    entry = xt_to_word.get(xt)
    if entry is None:
        print()
        return err(f"Unknown xt {xt}")
    typ = entry['type']
    if typ == 'builtin':
        return execute_one(entry['name'])
    if typ == 'colon':
        return exec_body(entry['body'])
    if typ == 'constant':
        stack.append(entry['value'])
        return True
    if typ == '2constant':
        d = entry['value']
        low = s16(d & 0xFFFF)
        high = s16((d >> 16) & 0xFFFF)
        stack.append(low)
        stack.append(high)
        return True
    if typ == 'variable':
        stack.append(entry['address'])
        return True
    if typ == '2variable':
        stack.append(entry['address'])
        return True
    if typ == 'create':
        stack.append(entry['address'])
        if 'does_body' in entry:
            return exec_body(entry['does_body'])
        return True
    if typ == 'vocabulary':
        context_vocab = entry.get('vocab_name', entry['name'])
        memory[CONTEXT_ADDR] = entry['address']
        stack.append(entry['address'])
        return True
    return True

def execute_one(token):
    if isinstance(token, int):
        stack.append(token)
        return True
    global exit_flag, current_def, last_defined, last_created_word
    global control_stack, do_stack, tib, memory, last_buf
    global context_vocab, current_vocab, vocab_words
    token_u = token.upper()
    parsed = parse_number(token, memory.get(BASE_ADDR, 10))
    if parsed is not None:
        stack.append(parsed)
        return True

    if token_u == 'EDITOR':
        if 'EDITOR' not in user_words:
            addr = memory.get(HERE_ADDR, 1024)
            memory[HERE_ADDR] = addr + 2
            xt = assign_xt('EDITOR')
            user_words['EDITOR'] = {'name': 'EDITOR', 'type': 'vocabulary', 'immediate': False,
                                    'compile_only': False, 'xt': xt, 'address': addr,
                                    'vocab_name': 'EDITOR'}
            xt_to_word[xt] = user_words['EDITOR']
            vocab_words['EDITOR'] = set()
        context_vocab = 'EDITOR'
        memory[CONTEXT_ADDR] = user_words['EDITOR']['address']
        return True

    entry = user_words.get(token_u)
    if entry and entry['type'] != 'builtin':
        if not is_word_visible(token_u):
            return err(f"Unknown word '{token}'")
        return exec_xt(entry['xt'])

    try:
        if token_u == 'EXECUTE':
            check(1, stack)
            xt = stack.pop()
            if isinstance(xt, int) and xt in xt_to_word:
                return exec_xt(xt)
            return err("EXECUTE: invalid xt")

        if token_u == ':':
            if memory.get(STATE_ADDR, 0) != 0:
                return err("Nested definitions not supported")
            name = next_word()
            if name is None: return err(": requires a name")
            name_u = name.upper()
            context_vocab = current_vocab
            memory[CONTEXT_ADDR] = memory.get(CURRENT_ADDR, 0)
            xt = assign_xt(name_u)
            user_words[name_u] = {'name': name_u, 'type': 'colon', 'immediate': False,
                                   'compile_only': False, 'xt': xt, 'body': []}
            xt_to_word[xt] = user_words[name_u]
            vocab_words.setdefault(current_vocab, set()).add(name_u)
            current_def = user_words[name_u]
            memory[STATE_ADDR] = 1
            return True
        elif token_u == ';':
            if memory.get(STATE_ADDR, 0) == 0:
                return err("';' in interpret mode")
            if current_def is None:
                return err("';' with no current definition")
            if control_stack:
                return err("Unbalanced control structure")
            if do_stack:
                return err("Unbalanced DO...LOOP")
            current_def['body'].append(XT_EXIT)
            last_defined = current_def['name']
            current_def = None
            memory[STATE_ADDR] = 0
            return True
        elif token_u == 'CONSTANT':
            check(1, stack)
            val = stack.pop()
            name = next_word()
            if name is None: return err("CONSTANT requires a name")
            name_u = name.upper()
            xt = assign_xt(name_u)
            user_words[name_u] = {'name': name_u, 'type': 'constant', 'immediate': False,
                                   'compile_only': False, 'xt': xt, 'value': val}
            xt_to_word[xt] = user_words[name_u]
            vocab_words.setdefault(current_vocab, set()).add(name_u)
            last_defined = name_u
            return True
        elif token_u == 'VARIABLE':
            name = next_word()
            if name is None: return err("VARIABLE requires a name")
            name_u = name.upper()
            addr = memory.get(HERE_ADDR, 1024)
            memory[HERE_ADDR] = addr + 2
            xt = assign_xt(name_u)
            user_words[name_u] = {'name': name_u, 'type': 'variable', 'immediate': False,
                                   'compile_only': False, 'xt': xt, 'address': addr}
            xt_to_word[xt] = user_words[name_u]
            vocab_words.setdefault(current_vocab, set()).add(name_u)
            last_defined = name_u
            return True
        elif token_u == 'CREATE':
            name = next_word()
            if name is None: return err("CREATE requires a name")
            name_u = name.upper()
            addr = memory.get(HERE_ADDR, 1024)
            xt = assign_xt(name_u)
            user_words[name_u] = {'name': name_u, 'type': 'create', 'immediate': False,
                                   'compile_only': False, 'xt': xt, 'address': addr}
            xt_to_word[xt] = user_words[name_u]
            vocab_words.setdefault(current_vocab, set()).add(name_u)
            last_defined = name_u
            last_created_word = name_u
            return True
        elif token_u == 'DOES>':
            if current_def is None:
                return err("DOES> not in a definition")
            current_def['body'].append(XT_DOES)
            return True
        elif token_u == "'":
            nw = next_word()
            if nw is None: return err("' : no word")
            nw_u = nw.upper()
            if not is_word_visible(nw_u):
                return err(f"' : '{nw}' not found")
            entry = user_words.get(nw_u)
            if entry is None:
                return err(f"' : '{nw}' not found")
            xt = entry['xt']
            if memory.get(STATE_ADDR, 0) != 0 and current_def is not None:
                current_def['body'].append(XT_LITERAL)
                current_def['body'].append(xt)
            else:
                stack.append(xt)
            return True
        elif token_u == '[':
            memory[STATE_ADDR] = 0
            return True
        elif token_u == ']':
            memory[STATE_ADDR] = 1
            return True
        elif token_u == 'IMMEDIATE':
            if last_defined and last_defined in user_words:
                user_words[last_defined]['immediate'] = True
            return True
        elif token_u == 'VLIST' or token_u == 'WORDS':
            names = list(user_words.keys())
            if names:
                sys.stdout.write(' ')
                sys.stdout.write(' '.join(reversed(names)))
                sys.stdout.write(' ')
            sys.stdout.flush()
            return True

        # === Control structures (compile-time only) ===
        elif token_u == 'IF':
            if current_def is None: return err("IF not in a definition")
            current_def['body'].append(XT_0BRANCH)
            control_stack.append(len(current_def['body']))
            current_def['body'].append(0)
            return True
        elif token_u == 'ELSE':
            if current_def is None: return err("ELSE not in a definition")
            if not control_stack: return err("ELSE without IF")
            if_pos = control_stack.pop()
            current_def['body'].append(XT_BRANCH)
            control_stack.append(len(current_def['body']))
            current_def['body'].append(0)
            current_def['body'][if_pos] = len(current_def['body']) - if_pos + 1
            return True
        elif token_u == 'THEN':
            if current_def is None: return err("THEN not in a definition")
            if not control_stack: return err("THEN without IF/ELSE")
            then_pos = control_stack.pop()
            current_def['body'][then_pos] = len(current_def['body']) - then_pos + 1
            return True
        elif token_u == 'BEGIN':
            if current_def is None: return err("BEGIN not in a definition")
            control_stack.append(len(current_def['body']))
            return True
        elif token_u == 'UNTIL':
            if current_def is None: return err("UNTIL not in a definition")
            if not control_stack: return err("UNTIL without BEGIN")
            begin_pos = control_stack.pop()
            current_def['body'].append(XT_0BRANCH)
            offset = begin_pos - (len(current_def['body']) - 1)
            current_def['body'].append(offset)
            return True
        elif token_u == 'WHILE':
            if current_def is None: return err("WHILE not in a definition")
            current_def['body'].append(XT_0BRANCH)
            control_stack.append(len(current_def['body']))
            current_def['body'].append(0)
            return True
        elif token_u == 'REPEAT':
            if current_def is None: return err("REPEAT not in a definition")
            if not control_stack: return err("REPEAT without WHILE")
            while_pos = control_stack.pop()
            if not control_stack: return err("REPEAT without BEGIN")
            begin_pos = control_stack.pop()
            current_def['body'].append(XT_BRANCH)
            offset = begin_pos - (len(current_def['body']) - 1)
            current_def['body'].append(offset)
            current_def['body'][while_pos] = len(current_def['body']) - while_pos + 1
            return True
        elif token_u == 'DO':
            if current_def is None: return err("DO not in a definition")
            current_def['body'].append(XT_DO)
            control_stack.append(len(current_def['body']) - 1)
            do_stack.append(len(current_def['body']) - 1)
            return True
        elif token_u == 'LOOP':
            if current_def is None: return err("LOOP not in a definition")
            if not control_stack: return err("LOOP without DO")
            do_pos = control_stack.pop()
            current_def['body'].append(XT_LOOP)
            offset = (do_pos + 1) - (len(current_def['body']) - 1)
            current_def['body'].append(offset)
            if do_stack: do_stack.pop()
            return True
        elif token_u == '+LOOP':
            if current_def is None: return err("+LOOP not in a definition")
            if not control_stack: return err("+LOOP without DO")
            do_pos = control_stack.pop()
            current_def['body'].append(XT_PLOOP)
            offset = (do_pos + 1) - (len(current_def['body']) - 1)
            current_def['body'].append(offset)
            if do_stack: do_stack.pop()
            return True
        elif token_u == 'I':
            if current_def is None: return err("I not in a definition")
            current_def['body'].append(XT_I)
            return True
        elif token_u == 'J':
            if current_def is None: return err("J not in a definition")
            current_def['body'].append(XT_J)
            return True
        elif token_u == 'LEAVE':
            if current_def is None: return err("LEAVE not in a definition")
            current_def['body'].append(XT_LEAVE)
            return True

        # === Advanced compiler ===
        elif token_u == 'COMPILE':
            if current_def is None:
                print()
                return err("COMPILE not in a definition")
            return err("COMPILE can only be used inside a colon definition")
        elif token_u == '[COMPILE]':
            if current_def is None: return err("[COMPILE] not in a definition")
            nw = next_word()
            if nw is None: return err("[COMPILE] needs a word")
            nw_u = nw.upper()
            entry = user_words.get(nw_u)
            if entry is None:
                return err(f"[COMPILE] : '{nw}' not found")
            current_def['body'].append(entry['xt'])
            return True
        elif token_u == 'FORGET':
            nw = next_word()
            if nw is None: return err("FORGET needs a word")
            nw_u = nw.upper()
            if nw_u not in user_words:
                return err(f"FORGET: {nw} not found")
            entry = user_words.get(nw_u)
            if entry and entry.get('type') == 'builtin':
                return err(f"FORGET: {nw} is a built-in word")
            if entry.get('type') != 'builtin':
                found = False
                for vocab_name in [current_vocab, 'FORTH']:
                    if nw_u in vocab_words.get(vocab_name, set()):
                        found = True
                        break
                if not found:
                    return err(f"FORGET: {nw} not in CURRENT or FORTH vocabulary")
            keys = list(user_words.keys())
            try:
                idx = keys.index(nw_u)
            except ValueError:
                return err(f"FORGET: {nw} not found")
            for w in keys[idx:]:
                entry_w = user_words.get(w)
                if entry_w:
                    del xt_to_word[entry_w['xt']]
                del user_words[w]
                for v in list(vocab_words.keys()):
                    vocab_words[v].discard(w)
                    if not vocab_words[v] and v != 'FORTH':
                        del vocab_words[v]
            return True
        elif token_u == 'DEFINITIONS':
            current_vocab = context_vocab
            memory[CURRENT_ADDR] = memory.get(CONTEXT_ADDR, 0)
            return True

        # === String output ===
        elif token_u == '."':
            to_in = memory.get(TOIN_ADDR, 0)
            # DON'T skip spaces - they're part of the string!
            #while to_in < len(tib) and tib[to_in] == ' ':
            #    to_in += 1
            start = to_in
            while to_in < len(tib) and tib[to_in] != '"':
                to_in += 1
            text = tib[start:to_in]
            if to_in < len(tib):
                to_in += 1
            memory[TOIN_ADDR] = to_in
            if current_def is not None:
                current_def['body'].append(XT_DOTSTRING)
                for ch in text:
                    current_def['body'].append(ord(ch))
                current_def['body'].append(0)
            else:
                sys.stdout.write(text)
                sys.stdout.flush()
            return True
        elif token_u == 'ALLOT':
            check(1, stack)
            n = stack.pop()
            if last_defined is None:
                return err("ALLOT: no word has been defined")
            addr = memory.get(HERE_ADDR, 1024)
            memory[HERE_ADDR] = addr + n
            return True
        elif token_u == 'EXIT':
            if current_def is None: return err("EXIT not in a definition")
            if do_stack:
                return err("EXIT inside DO...LOOP")
            current_def['body'].append(XT_EXIT)
            return True
        elif token_u == 'LITERAL':
            if current_def is None: return err("LITERAL not in a definition")
            check(1, stack)
            n = stack.pop()
            current_def['body'].append(XT_LITERAL)
            current_def['body'].append(n)
            return True
        elif token_u == 'QUERY':
            query()
            return True
        elif token_u == 'FORTH':
            context_vocab = 'FORTH'
            memory[CONTEXT_ADDR] = 0
            return True

        # === Missing Required Words ===
        elif token_u == 'CONVERT':
            if len(stack) < 3: return err("Stack underflow")
            addr = stack.pop()
            d_high = stack.pop()
            d_low = stack.pop()
            d = ((d_high & 0xFFFF) << 16) | (d_low & 0xFFFF)
            if d >= 0x80000000:
                d -= 0x100000000
            base = memory.get(BASE_ADDR, 10)
            pos = addr + 1
            while True:
                ch = memory.get(pos, 0) & 0xFF
                if 0x30 <= ch <= 0x39:
                    digit = ch - 0x30
                elif 0x41 <= ch <= 0x5A:
                    digit = ch - 0x41 + 10
                elif 0x61 <= ch <= 0x7A:
                    digit = ch - 0x61 + 10
                else:
                    break
                if digit >= base:
                    break
                d = d * base + digit
                pos += 1
            d = d & 0xFFFFFFFF
            stack.append(s16(d & 0xFFFF))
            stack.append(s16((d >> 16) & 0xFFFF))
            stack.append(pos)
            return True
        elif token_u == 'EXPECT':
            check(2, stack)
            n = stack.pop()
            addr = stack.pop()
            if n <= 0:
                return True
            count = 0
            while count < n:
                c = getch()
                if c is None:
                    break
                if isinstance(c, bytes):
                    c = c.decode('utf-8', errors='ignore')
                if c == '\r' or c == '\n':
                    break
                memory[addr + count] = ord(c) & 0xFF
                count += 1
            memory[addr + count] = 0
            if count + 1 < n:
                memory[addr + count + 1] = 0
            return True
        elif token_u == 'FIND':
            nw = next_word()
            if nw is None: return err("FIND: no word")
            nw_u = nw.upper()
            if is_word_visible(nw_u):
                entry = user_words.get(nw_u)
                if entry:
                    stack.append(entry['xt'])
                else:
                    stack.append(0)
            else:
                stack.append(0)
            return True
        elif token_u == 'VOCABULARY':
            name = next_word()
            if name is None: return err("VOCABULARY requires a name")
            name_u = name.upper()
            addr = memory.get(HERE_ADDR, 1024)
            memory[HERE_ADDR] = addr + 2
            xt = assign_xt(name_u)
            user_words[name_u] = {'name': name_u, 'type': 'vocabulary', 'immediate': False,
                                   'compile_only': False, 'xt': xt, 'address': addr,
                                   'vocab_name': name_u}
            xt_to_word[xt] = user_words[name_u]
            vocab_words[name_u] = set()
            last_defined = name_u
            return True

        # === Block / Mass storage ===
        elif token_u == 'BLOCK':
            check(1, stack)
            n = stack.pop()
            if n < 0: return err("BLOCK: block number must be >= 0")
            stack.append(do_block(n))
            return True
        elif token_u == 'BUFFER':
            check(1, stack)
            n = stack.pop()
            if n < 0: return err("BUFFER: block number must be >= 0")
            stack.append(do_buffer(n))
            return True
        elif token_u == 'EMPTY-BUFFERS':
            for i in range(NUM_BUF):
                buf_number[i] = 0
                buf_modified[i] = False
            last_buf = -1
            return True
        elif token_u == 'UPDATE':
            if last_buf >= 0:
                buf_modified[last_buf] = True
            return True
        elif token_u in ('SAVE-BUFFERS', 'FLUSH'):
            for i in range(NUM_BUF):
                if buf_modified[i] and buf_number[i] > 0:
                    write_block(buf_number[i], BLK_BUF_ADDR + i * BUF_SIZE)
                    buf_modified[i] = False
            return True
        elif token_u == 'LOAD':
            check(1, stack)
            n = stack.pop()
            addr = do_block(n)
            content = ''.join(chr(memory.get(addr + i, 0x20) & 0xFF) for i in range(BUF_SIZE))
            old_tib = tib
            old_to_in = memory.get(TOIN_ADDR, 0)
            old_blk = memory.get(BLK_ADDR, 0)
            tib = content
            memory[TOIN_ADDR] = 0
            memory[BLK_ADDR] = n
            r = interpret()
            tib = old_tib
            memory[TOIN_ADDR] = old_to_in
            memory[BLK_ADDR] = old_blk
            return r
        elif token_u == 'THRU':
            check(2, stack)
            n2 = stack.pop()
            n1 = stack.pop()
            for i in range(n1, n2 + 1):
                stack.append(i)
                if not execute_one('LOAD'):
                    return False
            return True
        elif token_u == 'LIST':
            check(1, stack)
            n = stack.pop()
            addr = do_block(n)
            sys.stdout.write(f"\nSCR # {n}\n")
            for line in range(16):
                sys.stdout.write(f"{line:3d} ")
                for col in range(64):
                    c = memory.get(addr + line * 64 + col, 0) & 0xFF
                    sys.stdout.write(chr(c) if 32 <= c <= 126 else ' ')
                sys.stdout.write('\n')
            sys.stdout.flush()
            memory[SCR_ADDR] = n
            return True
        elif token_u == 'SCR':
            stack.append(SCR_ADDR)
            return True
        elif token_u == '79-STANDARD':
            missing = [n for n in BUILTIN_NAMES if n not in user_words]
            if missing:
                return err(f"79-STANDARD: missing words: {missing}")
            return True

        # === Arithmetic ===
        if token_u == '+':
            check(2, stack); b = stack.pop(); a = stack.pop(); stack.append(s16(a + b))
        elif token_u == '-':
            check(2, stack); b = stack.pop(); a = stack.pop(); stack.append(s16(a - b))
        elif token_u == '*':
            check(2, stack); b = stack.pop(); a = stack.pop(); stack.append(s16(a * b))
        elif token_u == '/':
            check(2, stack); b = stack.pop(); a = stack.pop()
            if b == 0: return err("Division by zero")
            stack.append(s16(a // b))
        elif token_u == 'MOD':
            check(2, stack); b = stack.pop(); a = stack.pop()
            if b == 0: return err("Division by zero")
            stack.append(s16(a % b))
        elif token_u == '/MOD':
            check(2, stack); b = stack.pop(); a = stack.pop()
            if b == 0: return err("Division by zero")
            stack.append(s16(a // b)); stack.append(s16(a % b))
        elif token_u == '*/':
            check(3, stack); n3 = stack.pop(); n2 = stack.pop(); n1 = stack.pop()
            if n3 == 0: return err("Division by zero")
            stack.append(s16((n1 * n2) // n3))
        elif token_u == '*/MOD':
            check(3, stack); n3 = stack.pop(); n2 = stack.pop(); n1 = stack.pop()
            if n3 == 0: return err("Division by zero")
            prod = n1 * n2
            stack.append(s16(prod // n3)); stack.append(s16(prod % n3))
        elif token_u == '1+':
            check(1, stack); stack.append(s16(stack.pop() + 1))
        elif token_u == '1-':
            check(1, stack); stack.append(s16(stack.pop() - 1))
        elif token_u == '2+':
            check(1, stack); stack.append(s16(stack.pop() + 2))
        elif token_u == '2-':
            check(1, stack); stack.append(s16(stack.pop() - 2))
        elif token_u == 'NEGATE':
            check(1, stack); stack.append(s16(-stack.pop()))
        elif token_u == 'ABS':
            check(1, stack); stack.append(s16(abs(stack.pop())))
        elif token_u == 'MAX':
            check(2, stack); b = stack.pop(); a = stack.pop(); stack.append(a if a > b else b)
        elif token_u == 'MIN':
            check(2, stack); b = stack.pop(); a = stack.pop(); stack.append(a if a < b else b)

        # === Comparisons ===
        elif token_u == '0<':
            check(1, stack); stack.append(1 if stack.pop() < 0 else 0)
        elif token_u == '0=':
            check(1, stack); stack.append(1 if stack.pop() == 0 else 0)
        elif token_u == '0>':
            check(1, stack); stack.append(1 if stack.pop() > 0 else 0)
        elif token_u == '<':
            check(2, stack); b = stack.pop(); a = stack.pop(); stack.append(1 if a < b else 0)
        elif token_u == '=':
            check(2, stack); b = stack.pop(); a = stack.pop(); stack.append(1 if a == b else 0)
        elif token_u == '>':
            check(2, stack); b = stack.pop(); a = stack.pop(); stack.append(1 if a > b else 0)
        elif token_u == 'U<':
            check(2, stack); b = u16(stack.pop()); a = u16(stack.pop())
            stack.append(1 if a < b else 0)

        # === Stack ===
        elif token_u == 'DROP':
            check(1, stack); stack.pop()
        elif token_u == 'DUP':
            check(1, stack); stack.append(stack[-1])
        elif token_u == 'SWAP':
            check(2, stack); stack[-1], stack[-2] = stack[-2], stack[-1]
        elif token_u == 'OVER':
            check(2, stack); stack.append(stack[-2])
        elif token_u == 'ROT':
            check(3, stack); stack[-3], stack[-2], stack[-1] = stack[-1], stack[-3], stack[-2]
        elif token_u == '?DUP':
            check(1, stack)
            if stack[-1] != 0:
                stack.append(stack[-1])
        elif token_u == 'DEPTH':
            stack.append(len(stack))
        elif token_u == 'PICK':
            check(1, stack); n = stack.pop()
            if n < 1: return err("PICK: index must be >= 1")
            if n > len(stack): return err("PICK: index too large")
            stack.append(stack[-n])
        elif token_u == 'ROLL':
            check(1, stack); n = stack.pop()
            if n < 1: return err("ROLL: index must be >= 1")
            if n > len(stack): return err("ROLL: index too large")
            val = stack.pop(-n)
            stack.append(val)

        # === Logic ===
        elif token_u == 'AND':
            check(2, stack); b = stack.pop(); a = stack.pop(); stack.append(a & b)
        elif token_u == 'OR':
            check(2, stack); b = stack.pop(); a = stack.pop(); stack.append(a | b)
        elif token_u == 'XOR':
            check(2, stack); b = stack.pop(); a = stack.pop(); stack.append(a ^ b)
        elif token_u == 'NOT':
            check(1, stack); stack.append(0 if stack.pop() else 1)

        # === Return stack ===
        elif token_u == '>R':
            check(1, stack); return_stack.append(stack.pop())
        elif token_u == 'R>':
            if len(return_stack) < 1: return err("Return stack underflow")
            stack.append(return_stack.pop())
        elif token_u == 'R@':
            if len(return_stack) < 1: return err("Return stack underflow")
            stack.append(return_stack[-1])

        # === Memory ===
        elif token_u == '@':
            check(1, stack); addr = stack.pop(); stack.append(s16(memory.get(addr, 0)))
        elif token_u == '!':
            check(2, stack); addr = stack.pop(); val = stack.pop(); memory[addr] = s16(val)
        elif token_u == 'C@':
            check(1, stack); addr = stack.pop(); stack.append(memory.get(addr, 0) & 0xFF)
        elif token_u == 'C!':
            check(2, stack); addr = stack.pop(); val = stack.pop(); memory[addr] = val & 0xFF
        elif token_u == '+!':
            check(2, stack); addr = stack.pop(); n = stack.pop()
            memory[addr] = s16(memory.get(addr, 0) + n)
        elif token_u == 'FILL':
            check(3, stack); byte = stack.pop(); n = stack.pop(); addr = stack.pop()
            for i in range(n):
                memory[addr + i] = byte & 0xFF
        elif token_u == 'CMOVE':
            check(3, stack); n = stack.pop(); dst = stack.pop(); src = stack.pop()
            for i in range(n):
                memory[dst + i] = memory.get(src + i, 0) & 0xFF
        elif token_u == 'MOVE':
            check(3, stack); n = stack.pop(); dst = stack.pop(); src = stack.pop()
            for i in range(n):
                memory[dst + i * 2] = memory.get(src + i * 2, 0)
        elif token_u == ',':
            check(1, stack)
            n = stack.pop()
            addr = memory.get(HERE_ADDR, 1024)
            memory[addr] = s16(n & 0xFFFF)
            memory[HERE_ADDR] = addr + 2

        # === Unsigned arithmetic ===
        elif token_u == 'U*':
            check(2, stack); b = u16(stack.pop()); a = u16(stack.pop())
            prod = a * b
            low = s16(prod & 0xFFFF)
            high = s16((prod >> 16) & 0xFFFF)
            stack.append(low); stack.append(high)
        elif token_u == 'U/':
            check(2, stack); divisor = u16(stack.pop())
            if divisor == 0: return err("Division by zero")
            low = u16(stack.pop()); high = u16(stack.pop())
            ud = (high << 16) | low
            quot = s16((ud // divisor) & 0xFFFF)
            rem = s16((ud % divisor) & 0xFFFF)
            stack.append(quot); stack.append(rem)

        # === Double-number ===
        elif token_u == 'D+':
            if len(stack) < 4: return err("Stack underflow")
            d1 = d_from_stack(stack); d2 = d_from_stack(stack)
            d_to_stack(stack, d1 + d2)
        elif token_u == 'D<':
            if len(stack) < 4: return err("Stack underflow")
            d1 = d_from_stack(stack); d2 = d_from_stack(stack)
            stack.append(1 if d1 < d2 else 0)
        elif token_u == 'DNEGATE':
            if len(stack) < 2: return err("Stack underflow")
            d = d_from_stack(stack)
            d_to_stack(stack, -d)

        # === Double-number extensions ===
        elif token_u == 'D-':
            if len(stack) < 4: return err("Stack underflow")
            d1 = d_from_stack(stack); d2 = d_from_stack(stack)
            d_to_stack(stack, d1 - d2)
        elif token_u == 'D*':
            if len(stack) < 4: return err("Stack underflow")
            d1 = d_from_stack(stack)
            d2 = d_from_stack(stack)
            d_to_stack(stack, d1 * d2)
            return True
        elif token_u == 'D/':
            if len(stack) < 4: return err("Stack underflow")
            d1 = d_from_stack(stack)
            d2 = d_from_stack(stack)
            if d2 == 0: return err("Division by zero")
            d_to_stack(stack, d1 // d2)
            return True
        elif token_u == 'D0=':
            if len(stack) < 2: return err("Stack underflow")
            d = d_from_stack(stack)
            stack.append(1 if d == 0 else 0)
        elif token_u == 'D=':
            if len(stack) < 4: return err("Stack underflow")
            d1 = d_from_stack(stack); d2 = d_from_stack(stack)
            stack.append(1 if d1 == d2 else 0)
        elif token_u == 'DABS':
            if len(stack) < 2: return err("Stack underflow")
            d = d_from_stack(stack)
            d_to_stack(stack, abs(d))
        elif token_u == 'DMAX':
            if len(stack) < 4: return err("Stack underflow")
            d1 = d_from_stack(stack); d2 = d_from_stack(stack)
            d_to_stack(stack, d1 if d1 > d2 else d2)
        elif token_u == 'DMIN':
            if len(stack) < 4: return err("Stack underflow")
            d1 = d_from_stack(stack); d2 = d_from_stack(stack)
            d_to_stack(stack, d1 if d1 < d2 else d2)
        elif token_u == 'DU<':
            if len(stack) < 4: return err("Stack underflow")
            high1 = u16(stack.pop()); low1 = u16(stack.pop())
            high2 = u16(stack.pop()); low2 = u16(stack.pop())
            ud1 = (high1 << 16) | low1
            ud2 = (high2 << 16) | low2
            stack.append(1 if ud1 < ud2 else 0)
        elif token_u == '2DROP':
            check(2, stack); stack.pop(); stack.pop()
        elif token_u == '2DUP':
            check(2, stack)
            low = stack[-2]
            high = stack[-1]
            stack.append(low); stack.append(high)
        elif token_u == '2OVER':
            check(4, stack)
            stack.append(stack[-4]); stack.append(stack[-4])
        elif token_u == '2SWAP':
            check(4, stack)
            stack[-4], stack[-2] = stack[-2], stack[-4]
            stack[-3], stack[-1] = stack[-1], stack[-3]
        elif token_u == '2ROT':
            check(6, stack)
            stack[-6], stack[-5], stack[-4], stack[-3], stack[-2], stack[-1] = \
                stack[-4], stack[-3], stack[-2], stack[-1], stack[-6], stack[-5]
        elif token_u == '2!':
            check(3, stack)
            addr = stack.pop()
            high = stack.pop()
            low = stack.pop()
            memory[addr] = s16(high)
            memory[addr + 2] = s16(low)
        elif token_u == '2@':
            check(1, stack)
            addr = stack.pop()
            high = s16(memory.get(addr, 0))
            low = s16(memory.get(addr + 2, 0))
            stack.append(low); stack.append(high)
        elif token_u == '2CONSTANT':
            check(2, stack)
            high = stack.pop()
            low = stack.pop()
            d = ((high & 0xFFFF) << 16) | (low & 0xFFFF)
            d = d - 0x100000000 if d >= 0x80000000 else d
            name = next_word()
            if name is None: return err("2CONSTANT requires a name")
            name_u = name.upper()
            xt = assign_xt(name_u)
            user_words[name_u] = {'name': name_u, 'type': '2constant', 'immediate': False,
                                   'compile_only': False, 'xt': xt, 'value': d}
            xt_to_word[xt] = user_words[name_u]
            vocab_words.setdefault(current_vocab, set()).add(name_u)
            last_defined = name_u
            return True
        elif token_u == '2VARIABLE':
            name = next_word()
            if name is None: return err("2VARIABLE requires a name")
            name_u = name.upper()
            addr = memory.get(HERE_ADDR, 1024)
            memory[HERE_ADDR] = addr + 4
            xt = assign_xt(name_u)
            user_words[name_u] = {'name': name_u, 'type': '2variable', 'immediate': False,
                                   'compile_only': False, 'xt': xt, 'address': addr}
            xt_to_word[xt] = user_words[name_u]
            vocab_words.setdefault(current_vocab, set()).add(name_u)
            last_defined = name_u
            return True
        elif token_u == 'D.':
            check(2, stack)
            d = d_from_stack(stack)
            base = memory.get(BASE_ADDR, 10)
            if d < 0:
                sys.stdout.write(' -' + to_base_str_unsigned(-d, base) + ' ')
            else:
                sys.stdout.write(' ' + to_base_str_unsigned(d, base) + ' ')
            sys.stdout.flush()
        elif token_u == 'D.R':
            check(3, stack)
            n = stack.pop()
            d = d_from_stack(stack)
            base = memory.get(BASE_ADDR, 10)
            if d < 0:
                s = '-' + to_base_str_unsigned(-d, base)
            else:
                s = to_base_str_unsigned(d, base)
            for _ in range(n - len(s)):
                sys.stdout.write(' ')
            sys.stdout.write(s)
            sys.stdout.flush()

        # === Output ===
        elif token_u == '.':
            check(1, stack)
            val = stack.pop()
            base = memory.get(BASE_ADDR, 10)
            val_s = s16(val)
            if val_s < 0:
                sys.stdout.write(' -' + to_base_str_unsigned(-val_s, base) + ' ')
            else:
                sys.stdout.write(' ' + to_base_str_unsigned(val_s, base) + ' ')
            sys.stdout.flush()
        elif token_u == '.S':
            sys.stdout.write(' <' + str(len(stack)) + '> ')
            for i, val in enumerate(stack):
                if i > 0:
                    sys.stdout.write(' ')
                sys.stdout.write(str(val))
            sys.stdout.flush()
        elif token_u == 'EMIT':
            check(1, stack); sys.stdout.write(chr(stack.pop() & 0xFF)); sys.stdout.flush()
        elif token_u == 'CR':
            sys.stdout.write('\n'); sys.stdout.flush()
        elif token_u == 'SPACE':
            sys.stdout.write(' '); sys.stdout.flush()
        elif token_u == 'SPACES':
            check(1, stack); n = stack.pop()
            if n > 0:
                sys.stdout.write(' ' * n)
                sys.stdout.flush()
        elif token_u == 'TYPE':
            check(2, stack); n = stack.pop(); addr = stack.pop()
            for i in range(n):
                sys.stdout.write(chr(memory.get(addr + i, 0) & 0xFF))
            sys.stdout.flush()
        elif token_u == 'U.':
            check(1, stack)
            val = stack.pop() & 0xFFFF
            base = memory.get(BASE_ADDR, 10)
            sys.stdout.write(' ' + to_base_str_unsigned(val, base) + ' ')
            sys.stdout.flush()
        elif token_u == '?':
            check(1, stack); addr = stack.pop()
            val = memory.get(addr, 0)
            base = memory.get(BASE_ADDR, 10)
            val_s = s16(val)
            if val_s < 0:
                sys.stdout.write(' -' + to_base_str_unsigned(-val_s, base) + ' ')
            else:
                sys.stdout.write(' ' + to_base_str_unsigned(val_s, base) + ' ')
            sys.stdout.flush()

        # === Pictured output ===
        elif token_u == '<#':
            memory[HLD_ADDR] = memory.get(HERE_ADDR, 1024) + 68
        elif token_u == '#':
            check(2, stack)
            base = memory.get(BASE_ADDR, 10)
            high = u16(stack.pop())
            low = u16(stack.pop())
            ud = ((high & 0xFFFF) << 16) | (low & 0xFFFF)
            rem = ud % base
            quot = ud // base
            stack.append(s16(quot & 0xFFFF))
            stack.append(s16((quot >> 16) & 0xFFFF))
            digit_char = ord('0') + rem if rem < 10 else ord('A') + rem - 10
            hld = memory.get(HLD_ADDR, 0) - 1
            memory[HLD_ADDR] = hld
            memory[hld] = digit_char & 0xFF
        elif token_u == '#S':
            if len(stack) < 2:
                return err("Stack underflow")
            while True:
                base = memory.get(BASE_ADDR, 10)
                high = u16(stack.pop())
                low = u16(stack.pop())
                ud = ((high & 0xFFFF) << 16) | (low & 0xFFFF)
                rem = ud % base
                quot = ud // base
                stack.append(s16(quot & 0xFFFF))
                stack.append(s16((quot >> 16) & 0xFFFF))
                digit_char = ord('0') + rem if rem < 10 else ord('A') + rem - 10
                hld = memory.get(HLD_ADDR, 0) - 1
                memory[HLD_ADDR] = hld
                memory[hld] = digit_char & 0xFF
                if stack[-1] == 0 and stack[-2] == 0:
                    break
                if len(stack) < 2:
                    break
        elif token_u == '#>':
            check(2, stack)
            stack.pop()
            stack.pop()
            hld = memory.get(HLD_ADDR, 0)
            pad = memory.get(HERE_ADDR, 1024) + 68
            stack.append(hld)
            stack.append(pad - hld)
        elif token_u == 'HOLD':
            check(1, stack)
            c = stack.pop() & 0xFF
            hld = memory.get(HLD_ADDR, 0) - 1
            memory[HLD_ADDR] = hld
            memory[hld] = c
        elif token_u == 'SIGN':
            check(1, stack)
            n = stack.pop()
            if n < 0:
                hld = memory.get(HLD_ADDR, 0) - 1
                memory[HLD_ADDR] = hld
                memory[hld] = ord('-') & 0xFF

        # === Input ===
        elif token_u == 'KEY':
            while True:
                c = getch()
                if c is None:
                    continue
                if isinstance(c, bytes):
                    c = c.decode('utf-8', errors='ignore')
                stack.append(ord(c))
                break
        elif token_u == 'WORD':
            check(1, stack); delim = stack.pop() & 0xFF
            to_in = memory.get(TOIN_ADDR, 0)
            while to_in < len(tib) and ord(tib[to_in]) == delim:
                to_in += 1
            start = to_in
            while to_in < len(tib) and ord(tib[to_in]) != delim:
                to_in += 1
            word_len = to_in - start
            memory[WORD_BUF] = word_len
            for i in range(word_len):
                memory[WORD_BUF + 1 + i] = ord(tib[start + i]) & 0xFF
            if to_in < len(tib) and ord(tib[to_in]) == delim:
                to_in += 1
            memory[TOIN_ADDR] = to_in
            stack.append(WORD_BUF)
        elif token_u == 'CHAR':
            nw = next_word()
            if nw is None: return err("CHAR: no word")
            stack.append(ord(nw[0]))
        elif token_u == '(':
            to_in = memory.get(TOIN_ADDR, 0)
            if to_in >= len(tib) or (to_in < len(tib) and tib[to_in] != ' '):
                return err("Missing blank after (")
            to_in += 1
            while to_in < len(tib) and tib[to_in] != ')':
                to_in += 1
            if to_in >= len(tib):
                return err("Missing ')'")
            to_in += 1
            memory[TOIN_ADDR] = to_in

        # === System variables ===
        elif token_u == 'BASE':
            stack.append(BASE_ADDR)
        elif token_u == 'DECIMAL':
            memory[BASE_ADDR] = 10
        elif token_u == 'HEX':
            memory[BASE_ADDR] = 16
        elif token_u == 'HERE':
            stack.append(memory.get(HERE_ADDR, 1024))
        elif token_u == 'PAD':
            stack.append(memory.get(HERE_ADDR, 1024) + 68)
        elif token_u == '>IN':
            stack.append(TOIN_ADDR)
        elif token_u == 'BLK':
            stack.append(BLK_ADDR)
        elif token_u == 'STATE':
            stack.append(STATE_ADDR)
        elif token_u == 'CONTEXT':
            stack.append(CONTEXT_ADDR)
        elif token_u == 'CURRENT':
            stack.append(CURRENT_ADDR)
        elif token_u == 'TIB':
            stack.append(TIB_ADDR)
            return True
        # === String ===
        elif token_u == 'COUNT':
            check(1, stack); addr = stack.pop()
            n = memory.get(addr, 0) & 0xFF
            stack.append(addr + 1)
            stack.append(n)
        elif token_u == '-TRAILING':
            check(2, stack); n1 = stack.pop(); addr = stack.pop()
            while n1 > 0 and memory.get(addr + n1 - 1, 0) == 32:
                n1 -= 1
            stack.append(addr)
            stack.append(n1)

        # === System ===
        elif token_u == 'ABORT':
            stack.clear(); return_stack.clear()
            control_stack.clear(); do_stack.clear()
            return False
        elif token_u == 'QUIT':
            return_stack.clear()
            control_stack.clear(); do_stack.clear()
            return True
        elif token_u == 'BYE':
            print("\nGoodbye!")
            exit_flag = True
            return True
        elif token_u == 'COLD':
            init_sys()
            print("\nCOLD start complete")
            return True
        elif token_u == 'WARM':
            stack.clear()
            return_stack.clear()
            memory[STATE_ADDR] = 0
            memory[TOIN_ADDR] = 0
            memory[BLK_ADDR] = 0
            tib = ""
            print("\nWARM start complete")
            return True
        elif token_u == 'SEE':
            nw = next_word()
            if nw is None: return err("SEE: no word")
            nw_u = nw.upper()
            entry = user_words.get(nw_u)
            if entry is None:
                return err(f"SEE: {nw} not found")
            typ = entry['type']
            if typ == 'builtin':
                sys.stdout.write(f" {nw_u}")
            elif typ == 'colon':
                sys.stdout.write(f" : {nw_u}")
                decompile_body(entry['body'])
                sys.stdout.write(" ;")
            elif typ == 'constant':
                sys.stdout.write(f" {entry['value']} CONSTANT {nw_u}")
            elif typ == '2constant':
                d = entry['value']
                low = s16(d & 0xFFFF)
                high = s16((d >> 16) & 0xFFFF)
                sys.stdout.write(f" {low} {high} 2CONSTANT {nw_u}")
            elif typ == 'variable':
                sys.stdout.write(f" VARIABLE {nw_u}")
            elif typ == '2variable':
                sys.stdout.write(f" 2VARIABLE {nw_u}")
            elif typ == 'create':
                sys.stdout.write(f" CREATE {nw_u}")
                if 'does_body' in entry:
                    sys.stdout.write(" ... DOES> ...")
            elif typ == 'vocabulary':
                sys.stdout.write(f" VOCABULARY {nw_u}")
            sys.stdout.flush()
            return True
        else:
            #print()
            #print(f"Error: Unknown word '{token}'", file=sys.stderr)
            return err(f"Unknown word '{token}'")
            return False
    except RuntimeError as e:
        return err(str(e))
    return True

def interpret():
    global stack, return_stack, memory, tib, do_stack
    while True:
        token = next_word()
        if token is None:
            break
        token_u = token.upper()
        state = memory.get(STATE_ADDR, 0)
        entry = user_words.get(token_u)
        is_immediate = entry.get('immediate', False) if entry else (token_u in BUILTIN_IMMEDIATE)
        is_compile_only = entry and entry.get('compile_only')

        if state != 0 and not is_immediate:
            if current_def is None:
                return err("Compile mode but no current definition")
            parsed = parse_number(token, memory.get(BASE_ADDR, 10))
            if parsed is not None:
                current_def['body'].append(XT_LITERAL)
                current_def['body'].append(parsed)
            else:
                if not is_word_visible(token_u):
                    print()
                    return err(f"Unknown word '{token}'")
                word_entry = user_words.get(token_u)
                if word_entry:
                    current_def['body'].append(word_entry['xt'])
                else:
                    print()
                    return err(f"Unknown word '{token}'")
        else:
            if is_compile_only:
                return err(f"{token_u} is compile-only")
            if not execute_one(token):
                return False
        if exit_flag:
            return None
    return True

def main():
    print("fig-FORTH 79")
    print("Type 'bye' to exit\n")
    while True:
        query()
        result = interpret()
        if result is None:
            break
        if result:
            print(" ok", end='')
            sys.stdout.flush()
        print()

if __name__ == "__main__":
    main()

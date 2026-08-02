import os

BUF_SIZE = 1024
LINE_LEN = 64
BLOCK_FILE = 'data/blocks.fb'

def put_block(f, n, lines):
    offset = n * BUF_SIZE
    f.seek(offset)
    for line in lines:
        line = line.ljust(LINE_LEN)[:LINE_LEN]
        f.write(line.encode('ascii'))

def pad_to(f, n):
    offset = n * BUF_SIZE
    if f.tell() < offset:
        f.write(b' ' * (offset - f.tell()))

# Ensure data directory exists
os.makedirs('data', exist_ok=True)

with open(BLOCK_FILE, 'wb') as f:
    f.truncate(0)

    # Screen 70 — Editor vocabulary, LINE, L (list), F (fill), N (next), B (back)
    put_block(f, 70, [
        "( EDITOR - Block Screen Editor  70 LOAD )",
        "( Commands: L F N B E P D               )",
        "VOCABULARY EDITOR                        ",
        "EDITOR DEFINITIONS                       ",
        ": LINE ( n -- addr )                     ",
        "  64 * SCR @ BLOCK + ;                   ",
        ": L ( -- )  CR  .\" Scr \" SCR @ . CR     ",
        "  16 0 DO  CR I . SPACE  I LINE          ",
        "  64 TYPE  LOOP CR ;                     ",
        ": F ( -- )  SCR @ BUFFER                 ",
        "  1024 32 FILL UPDATE ;                  ",
        ": N  SCR @ 1+  LIST ;                    ",
        ": B  SCR @ 1-  LIST ;                    ",
        "71 LOAD 72 LOAD                          ",
        "                                         ",
        "                                         ",
    ])

    pad_to(f, 71)

    # Screen 71 — E (edit inline), P (put/insert inline)
    put_block(f, 71, [
        "( EDITOR cont'd )                         ",
        "VARIABLE L#                               ",
        ": E ( n -- )  L# !  SCR @ BLOCK          ",
        "  DUP  L# @ 64 * +  64 32 FILL           ",
        "  L# @ 64 * +  0 WORD                    ",
        "  COUNT  64 MIN  >R  SWAP  R>  CMOVE     ",
        "  UPDATE ;                               ",
        ": P ( n -- )  L# !  SCR @ BUFFER         ",
        "  L# @ 15 DO  DUP I 1- 64 * +            ",
        "  OVER I 64 * +  64 CMOVE  -1 +LOOP      ",
        "  DROP  L# @ LINE  64 32 FILL            ",
        "  L# @ LINE  0 WORD                      ",
        "  COUNT  64 MIN  >R  SWAP  R>  CMOVE     ",
        "  UPDATE ;                               ",
        "                                         ",
        "                                         ",
    ])
    
    pad_to(f, 72)

    # Screen 72 — D (delete), T (type line), ED (loader)
    put_block(f, 72, [
        "( EDITOR cont'd )                         ",
        ": D ( n -- )  L# !  SCR @ BUFFER         ",
        "  15 L# @ 1+ DO  DUP I 64 * +            ",
        "  OVER I 1- 64 * +  64 CMOVE  LOOP       ",
        "  DROP  SCR @ BLOCK  15 64 * +           ",
        "  64 32 FILL  UPDATE ;                   ",
        ": T ( n -- )  DUP L# !  LINE 64 TYPE ;    ",
        "FORTH DEFINITIONS                         ",
        ": ED 70 LOAD ;                            ",
        "                                         ",
        "                                         ",
        "                                         ",
        "                                         ",
        "                                         ",
        "                                         ",
        "                                         ",
        "                                         ",
    ])

print("data/blocks.fb created")

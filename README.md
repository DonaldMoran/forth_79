# fig‑FORTH 79

A portable **fig‑FORTH 79** REPL in Python, compliant with the  
[FORTH‑79 Standard](https://www.complang.tuwien.ac.at/forth/fth79std/FORTH-79.TXT).  
Single‑file implementation with a block‑screen editor written in FORTH itself (screens 70–72).

---

# Defining Custom Words

You can extend the Forth environment by defining your own words. For example, to clear the terminal screen:
forth

```sh
: PAGE  27 EMIT 91 EMIT 50 EMIT 74 EMIT 27 EMIT 91 EMIT 72 EMIT ;
```
This sends the ANSI escape sequence to clear the screen and move the cursor home. After defining it, simply type PAGE to clear the terminal.

---

## Compliance

| Component | Status |
|----------|--------|
| Required Word Set (Nucleus + Interpreter + Compiler + Device) | **100%** — 149/149 words |
| Double Number Extension (18 words) | **100%** — 18/18 words |
| Block screen editor (screens 70–72) | Working (self‑bootstrapping) |
| 16‑bit signed cell arithmetic, 64K address space | Implemented |

Extra words beyond the standard: `.S`, `BYE`, `CHAR`, `HEX`, `SEE`, `U<`, `VLIST`, `WORDS`, `THRU`, `FLUSH` (fig‑FORTH alias for `SAVE-BUFFERS`), `TIB`, `COLD`, `WARM`.

---

## Windows Installation

On Windows, the `getch` package is automatically skipped during installation 
(since Windows has built-in keyboard input support via `msvcrt`). You'll see 
a clean, error-free installation:

---

## Quick Start

```sh
# Clone the repository
git clone https://github.com/DonaldMoran/forth_79.git
cd forth_79
```

# Linux Easy mode (auto-creates venv and blocks.fb)
```sh
./run.sh
```
or
# Windows Easy mode (auto-creates venv and blocks.fb)
```sh
run.bat
```

# Manual setup:
```sh
python3 -m venv venv
```
## Linux
```sh
source venv/bin/activate
```
## Windows
```sh
pip install -r requirements.txt
```
# Creates data/blocks.fb
```sh
python3 src/mkblocks.py

python3 src/main.py
```

Load the editor:

```forth
70 LOAD
```

Building a Standalone Binary

Use ./scripts/linux/install.sh to compile a single‑file executable via PyInstaller.

The script also:

    Generates an icon (icon.png + icon.ico) with ImageMagick

    Creates a local Linux .desktop launcher (forth79.desktop)

Build
```sh

# One-time setup (only needed once per clone)
python3 -m venv venv && source venv/bin/activate

# Build
./scripts/linux/install.sh
```

Artifacts:

    dist/forth79 (standalone binary)

    icon.png, icon.ico, forth79.desktop (project directory)

Run the binary:
```sh
dist/forth79
```
Uninstall

To clean up everything install.sh created (binary, build cache, icons, desktop entry, pip packages):
```sh
./scripts/linux/uninstall.sh
```
To also remove the virtual environment:
```sh
CLEAN_VENV=1 ./scripts/linux/uninstall.sh
```

Desktop Launcher for linux

The generated forth79.desktop is a local .desktop file with usage comments at the top.
It works in-place (double‑click or gtk-launch forth79.desktop).

To add it to your system application menu:

## Per user:
```sh
cp forth79.desktop ~/.local/share/applications/
```

## System-wide:
```sh
sudo cp forth79.desktop /usr/share/applications/
```

# Architecture

    16‑bit cells, signed two’s complement arithmetic, modulo 64K addressing

    Flat byte‑addressed memory via a Python dict

    System variables at fixed low addresses:
    BASE_ADDR=0, STATE_ADDR=2, TOIN_ADDR=4, BLK_ADDR=6, CONTEXT_ADDR=8,
    CURRENT_ADDR=10, HERE_ADDR=12, HLD_ADDR=14, SCR_ADDR=16, TIB_ADDR=2048

    Dictionary starts at HERE_ADDR (1024).
    Colon word bodies store execution tokens (xts) as integers.
    Internal xts are negative (−1 to −12), user xts start at 1.

    Block storage: 73 blocks × 1024 bytes in blocks.fb.
    Two memory buffers at BLK_BUF_ADDR (8192).
    Missing blocks are space‑filled on read; SAVE-BUFFERS/FLUSH creates the file if absent.

    Vocabulary system: FORTH is default.
    CONTEXT and CURRENT manage search order.
    Vocabulary words (FORTH, EDITOR, etc.) switch CONTEXT without pushing an address.

    Editor text input: E and P use 0 WORD COUNT to read the rest of the input line.

# Screen Editor

The editor is written in FORTH on screens 70–72.

## Load and enter the editor:

70 LOAD       \ load the editor
EDITOR        \ switch to editor vocabulary

## Commands

Command	Action
L	List current screen (SCR) with line numbers
F	Fill current screen with spaces
N	Next screen (SCR+1) and list
B	Back screen (SCR−1) and list
n E <text>	Replace line n with text
n P <text>	Insert a line before n
n D	Delete line n
n T	Type line n

# Return to FORTH:

FORTH
SAVE-BUFFERS
FLUSH
ED            \ reload editor anytime

# Loading Screens

n LIST        \ display screen n
n LOAD        \ interpret screen n
n1 n2 THRU    \ load screens n1 through n2 inclusive

# Bootstrapping the Editor Without mkblocks.py

If blocks.fb doesn’t exist or screen 70 is empty, define the editor vocabulary manually:
forth

# SCR # 70
```sh
  0 ( EDITOR - Block Screen Editor  70 LOAD )                       
  1 ( Commands: L F N B E P D               )                       
  2 VOCABULARY EDITOR                                               
  3 EDITOR DEFINITIONS                                              
  4 : LINE ( n -- addr )                                            
  5   64 * SCR @ BLOCK + ;                                          
  6 : L ( -- )  CR  ." Scr " SCR @ . CR                             
  7   16 0 DO  CR I . SPACE  I LINE                                 
  8   64 TYPE  LOOP CR ;                                            
  9 : F ( -- )  SCR @ BUFFER                                        
 10   1024 32 FILL UPDATE ;                                         
 11 : N  SCR @ 1+  LIST ;                                           
 12 : B  SCR @ 1-  LIST ;                                           
 13 71 LOAD 72 LOAD                                                 
 14                                                                 
 15
```

# SCR # 71
```sh
  0 ( EDITOR cont'd )                                               
  1 VARIABLE L#                                                     
  2 : E ( n -- )  L# !  SCR @ BLOCK                                 
  3   DUP  L# @ 64 * +  64 32 FILL                                  
  4   L# @ 64 * +  0 WORD                                           
  5   COUNT  64 MIN  >R  SWAP  R>  CMOVE                            
  6   UPDATE ;                                                      
  7 : P ( n -- )  L# !  SCR @ BUFFER                                
  8   L# @ 15 DO  DUP I 1- 64 * +                                   
  9   OVER I 64 * +  64 CMOVE  -1 +LOOP                             
 10   DROP  L# @ LINE  64 32 FILL                                   
 11   L# @ LINE  0 WORD                                             
 12   COUNT  64 MIN  >R  SWAP  R>  CMOVE                            
 13   UPDATE ;                                                      
 14                                                                 
 15
```

# SCR # 72
```sh
  0 ( EDITOR cont'd )                                               
  1 : D ( n -- )  L# !  SCR @ BUFFER                                
  2   15 L# @ 1+ DO  DUP I 64 * +                                   
  3   OVER I 1- 64 * +  64 CMOVE  LOOP                              
  4   DROP  SCR @ BLOCK  15 64 * +                                  
  5   64 32 FILL  UPDATE ;                                          
  6 : T ( n -- )  DUP L# !  LINE 64 TYPE ;                          
  7 FORTH DEFINITIONS                                               
  8 : ED 70 LOAD ;                                                  
  9                                                                 
 10                                                                 
 11                                                                 
 12                                                                 
 13                                                                 
 14                                                                 
 15
```

Once defined, use the editor to populate screens 70–72, then SAVE-BUFFERS.
Block File

blocks.fb stores 73 blocks × 1024 bytes (16 lines × 64 chars).
Created automatically by mkblocks.py.
Missing blocks read as spaces; SAVE-BUFFERS/FLUSH creates the file if absent.

# Known Limitations

    Two block buffers only — heavy loading may cause thrashing

    No write‑back on buffer reassignment (only on explicit SAVE-BUFFERS/FLUSH)

    No built‑in disk formatting / cold‑start (use mkblocks.py)

    No test suite

# Requirements

    Python 3.x

    (Optional) ImageMagick — for icon generation during install.sh

        Fedora: sudo dnf install ImageMagick

        Debian/Ubuntu: sudo apt install imagemagick

# License

MIT License — see the LICENSE file.

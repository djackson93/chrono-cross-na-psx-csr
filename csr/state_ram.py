"""Pull the PS1 main RAM (2 MB) out of a BizHawk (Octoshock) .State file.

    python -m csr.state_ram some.State ram.bin

A .State is a zip; Core.bin holds the emulator state with main RAM starting
at byte 6. Useful with: python -m csr.decompile --ram ram.bin --range ...
"""
import sys, zipfile

def main():
    core = zipfile.ZipFile(sys.argv[1]).read('Core.bin')
    open(sys.argv[2], 'wb').write(core[6:6 + 0x200000])
    print('wrote', sys.argv[2])

if __name__ == '__main__':
    main()

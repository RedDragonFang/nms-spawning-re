#!/usr/bin/env python3
"""Minimal PE section reader: map VAs to file offsets and read constants.

Used to pin .rdata/.data constants (floats, tables, reflection enums) in
NMS.exe without Ghidra. Example:
    from pe_reader import PE
    p = PE("work/bin/NMS.exe"); p.f32(0x144bf61bc)  # -> 113.0
"""
import struct, sys, mmap
class PE:
    def __init__(s, path):
        s.f=open(path,'rb'); s.m=mmap.mmap(s.f.fileno(),0,access=mmap.ACCESS_READ)
        e=struct.unpack_from('<I',s.m,0x3c)[0]; n=struct.unpack_from('<H',s.m,e+6)[0]; osz=struct.unpack_from('<H',s.m,e+20)[0]
        s.base=struct.unpack_from('<Q',s.m,e+24+24)[0]; s.secs=[]
        for i in range(n):
            o=e+24+osz+40*i; name=s.m[o:o+8].rstrip(b'\0').decode(errors='replace')
            vsz,va,rsz,raw=struct.unpack_from('<IIII',s.m,o+8); s.secs.append((name,va,vsz,raw,rsz))
    def off(s,addr):
        rva=addr-s.base
        for n,va,vsz,raw,rsz in s.secs:
            if va<=rva<va+max(vsz,rsz): return raw+rva-va
    def addr(s,off):
        for n,va,vsz,raw,rsz in s.secs:
            if raw<=off<raw+rsz: return s.base+va+off-raw
    def read(s,addr,n): o=s.off(addr); return s.m[o:o+n]
    def f32(s,addr): return struct.unpack('<f',s.read(addr,4))[0]
    def find(s,pat):
        i=s.m.find(pat)
        while i!=-1: yield s.addr(i); i=s.m.find(pat,i+1)

#!/usr/bin/env python3
"""
build_patch_blob.py — Assemble and Capstone-verify the ARMv7E-M Thumb-2 machine
code blob for Sheeran Looper+ v2.0.0.16 (Region 1, XIP Flash cave @ 0x600B6C34).

Layout at 0x600B6C34 (app.bin offset 0x71C34, 972 bytes of zero padding):
  0x600B6C34 (16 bytes): PATCH_CFG struct (editable directly in Sheeran Looper+ Mod Studio)
    +0x00 u8  magic       = 0x53 ('S')
    +0x01 u8  flags       = bit0:midi_en, bit1:enc_en, bit2:osd_en,
                            bit3:midi_omni, bit4:enc_invert,
                            bit5:enc_active_track (0=Both Loops, 1=Active Track A/B)
    +0x02 u8  cc_both     = 7    (0xFF = disabled)
    +0x03 u8  cc_loop_a   = 20   (0xFF = disabled)
    +0x04 u8  cc_loop_b   = 21   (0xFF = disabled)
    +0x05 u8  enc_step    = 4    (1..16)
    +0x06 u8  init_vol    = 127  (0..127)
    +0x07 u8  osd_secs    = 2    (1..10)
    +0x08..0F reserved    = 0
  0x600B6C44+: Thumb-2 handlers (midi_cc_handler, enc_handler, tick_handler)
               + 32-bit literal pool.

RAM State at 0x202517E0 (16 bytes in unused OCRAM tail):
    +0x00 u32 magic       = 0x534C5631 ('1VLS')
    +0x04 u8  vol_step_a  = 0..127 (Track A & Both Loops shared step)
    +0x05 u8  osd_active  = 0 or 1
    +0x06 u8  vol_step_b  = 0..127 (Track B independent step)
    +0x08 u32 osd_start   = PIT/GPT tick snapshot (*0x401EC024)
"""

from __future__ import annotations

import json
import struct
import capstone

BASE_ADDR = 0x600B6C34
CFG_SIZE = 16
CODE_BASE = BASE_ADDR + CFG_SIZE  # 0x600B6C44

STATE_ADDR = 0x202517E0
STATE_MAGIC = 0x534C5631

# Verified firmware addresses (app.elf v2.0.0.16)
ADDR_MIDI_SRC = 0x20000010          # u8 DAT_20000010
ADDR_MIDI_CH = 0x20000011           # u8 DAT_20000011
ADDR_MIDI_EXTCTRL = 0x20000013      # u8 DAT_20000013
ADDR_SYSCLK = 0x200000C0            # u32 DAT_200000C0
ADDR_MIXER_A = 0x200031FE           # u16 Loop A target Q14 gain
ADDR_MIXER_B = 0x20003200           # u16 Loop B target Q14 gain
ADDR_ACTIVE_TRACK_PTR = 0x200032E8  # CParameter* DAT_200032e8; active track @ *(u8*)(ptr + 4) (0=A, 1=B)
ADDR_LUT = 0x0002EAD2               # u16[128] Q14 audio-taper LUT
ADDR_TIMER = 0x401EC024             # u32 hardware timer counter
ADDR_SHOW_BANNER = 0x20217429       # FUN_20217428(page, show) (Thumb)
ADDR_INVALIDATE = 0x202200D9        # FUN_202200d8(widget) (Thumb)
ADDR_ORIG_TICK = 0x20217279         # CPagePerformance::tick (Thumb)


class ThumbAsm:
    """Minimal, explicit ARMv7E-M Thumb-2 assembler for verified code generation."""

    def __init__(self, base: int):
        self.base = base
        self.buf = bytearray()
        self.labels: dict[str, int] = {}
        self.fixups: list[tuple[int, str, str, int]] = []
        self.literals: list[tuple[str, int]] = []
        self.lit_map: dict[int, str] = {}

    @property
    def pc(self) -> int:
        return self.base + len(self.buf)

    def label(self, name: str) -> None:
        self.labels[name] = self.pc

    def emit16(self, hw: int) -> None:
        self.buf.extend(struct.pack("<H", hw & 0xFFFF))

    def emit32(self, hw1: int, hw2: int) -> None:
        self.buf.extend(struct.pack("<HH", hw1 & 0xFFFF, hw2 & 0xFFFF))

    def align4(self) -> None:
        if len(self.buf) % 4 != 0:
            self.emit16(0xBF00)  # nop

    def word(self, val: int) -> None:
        self.buf.extend(struct.pack("<I", val & 0xFFFFFFFF))

    def lit(self, val: int) -> str:
        val &= 0xFFFFFFFF
        if val not in self.lit_map:
            name = f"__lit_{len(self.literals)}"
            self.lit_map[val] = name
            self.literals.append((name, val))
        return self.lit_map[val]

    # --- 16-bit Thumb instructions ---
    def push(self, regs: list[int], lr: bool = False) -> None:
        mask = sum(1 << r for r in regs)
        self.emit16(0xB400 | (0x0100 if lr else 0) | mask)

    def pop(self, regs: list[int], pc: bool = False) -> None:
        mask = sum(1 << r for r in regs)
        self.emit16(0xBC00 | (0x0100 if pc else 0) | mask)

    def movs_imm(self, rd: int, imm8: int) -> None:
        assert 0 <= rd <= 7 and 0 <= imm8 <= 255
        self.emit16(0x2000 | (rd << 8) | imm8)

    def mov_reg(self, rd: int, rm: int) -> None:
        d = (rd >> 3) & 1
        self.emit16(0x4600 | (d << 7) | (rm << 3) | (rd & 7))

    def cmp_imm(self, rn: int, imm8: int) -> None:
        assert 0 <= rn <= 7 and 0 <= imm8 <= 255
        self.emit16(0x2800 | (rn << 8) | imm8)

    def cmp_reg(self, rn: int, rm: int) -> None:
        assert 0 <= rn <= 7 and 0 <= rm <= 7
        self.emit16(0x4280 | (rm << 3) | rn)

    def adds_imm3(self, rd: int, rn: int, imm3: int) -> None:
        self.emit16(0x1C00 | (imm3 << 6) | (rn << 3) | rd)

    def adds_imm8(self, rd: int, imm8: int) -> None:
        self.emit16(0x3000 | (rd << 8) | imm8)

    def adds_reg(self, rd: int, rn: int, rm: int) -> None:
        self.emit16(0x1800 | (rm << 6) | (rn << 3) | rd)

    def subs_reg(self, rd: int, rn: int, rm: int) -> None:
        self.emit16(0x1A00 | (rm << 6) | (rn << 3) | rd)

    def rsbs_0(self, rd: int, rn: int) -> None:
        self.emit16(0x4240 | (rn << 3) | rd)

    def muls(self, rd: int, rm: int) -> None:
        self.emit16(0x4340 | (rm << 3) | rd)

    def lsls_imm(self, rd: int, rm: int, imm5: int) -> None:
        self.emit16(0x0000 | (imm5 << 6) | (rm << 3) | rd)

    def ands_imm_w(self, rd: int, rn: int, imm8: int) -> None:
        # AND.W rd, rn, #imm8 (Thumb-2 T1)
        self.emit32(0xF000 | rn, (rd << 8) | imm8)

    def tst_imm_w(self, rn: int, imm8: int) -> None:
        # TST.W rn, #imm8 (ANDS.W PC, rn, #imm8)
        self.emit32(0xF010 | rn, 0x0F00 | imm8)

    def ldr_lit(self, rt: int, val: int) -> None:
        name = self.lit(val)
        pos = len(self.buf)
        self.emit16(0x4800 | (rt << 8))
        self.fixups.append((pos, "ldr_lit", name, rt))

    def ldr_sp(self, rt: int, imm_bytes: int) -> None:
        assert imm_bytes % 4 == 0 and imm_bytes < 1024
        self.emit16(0x9800 | (rt << 8) | (imm_bytes >> 2))

    def ldr_imm(self, rt: int, rn: int, imm_bytes: int = 0) -> None:
        assert imm_bytes % 4 == 0 and imm_bytes < 128
        self.emit16(0x6800 | ((imm_bytes >> 2) << 6) | (rn << 3) | rt)

    def str_imm(self, rt: int, rn: int, imm_bytes: int = 0) -> None:
        assert imm_bytes % 4 == 0 and imm_bytes < 128
        self.emit16(0x6000 | ((imm_bytes >> 2) << 6) | (rn << 3) | rt)

    def ldrb_imm(self, rt: int, rn: int, imm5: int = 0) -> None:
        assert 0 <= imm5 <= 31
        self.emit16(0x7800 | (imm5 << 6) | (rn << 3) | rt)

    def strb_imm(self, rt: int, rn: int, imm5: int = 0) -> None:
        assert 0 <= imm5 <= 31
        self.emit16(0x7000 | (imm5 << 6) | (rn << 3) | rt)

    def ldrh_reg(self, rt: int, rn: int, rm: int) -> None:
        self.emit16(0x5A00 | (rm << 6) | (rn << 3) | rt)

    def strh_imm(self, rt: int, rn: int, imm_bytes: int = 0) -> None:
        assert imm_bytes % 2 == 0 and imm_bytes < 64
        self.emit16(0x8000 | ((imm_bytes >> 1) << 6) | (rn << 3) | rt)

    def ldr_w_imm12(self, rt: int, rn: int, imm12: int) -> None:
        assert 0 <= imm12 <= 0xFFF
        self.emit32(0xF8D0 | rn, (rt << 12) | imm12)

    def str_w_imm12(self, rt: int, rn: int, imm12: int) -> None:
        assert 0 <= imm12 <= 0xFFF
        self.emit32(0xF8C0 | rn, (rt << 12) | imm12)

    def addw_imm12(self, rd: int, rn: int, imm12: int) -> None:
        # ADDW rd, rn, #imm12 (T4)
        i = (imm12 >> 11) & 1
        imm3 = (imm12 >> 8) & 7
        imm8 = imm12 & 0xFF
        self.emit32(0xF200 | (i << 10) | rn, (imm3 << 12) | (rd << 8) | imm8)

    def udiv(self, rd: int, rn: int, rm: int) -> None:
        self.emit32(0xFBB0 | rn, 0xF0F0 | (rd << 8) | rm)

    def bx(self, rm: int) -> None:
        self.emit16(0x4700 | (rm << 3))

    def blx(self, rm: int) -> None:
        self.emit16(0x4780 | (rm << 3))

    def b_cond(self, cond: int, target: str) -> None:
        pos = len(self.buf)
        self.emit16(0xD000 | (cond << 8))
        self.fixups.append((pos, "b_cond", target, cond))

    def b(self, target: str) -> None:
        pos = len(self.buf)
        self.emit16(0xE000)
        self.fixups.append((pos, "b", target, 0))

    def emit_literals(self) -> None:
        self.align4()
        for name, val in self.literals:
            self.label(name)
            self.word(val)

    def finalize(self) -> bytes:
        for pos, kind, target, extra in self.fixups:
            pc = self.base + pos + 4
            taddr = self.labels[target]
            if kind == "ldr_lit":
                base_pc = pc & ~3
                diff = taddr - base_pc
                assert diff >= 0 and diff % 4 == 0 and diff < 1024, (
                    f"ldr_lit out of range: {target} diff={diff}"
                )
                hw = 0x4800 | (extra << 8) | (diff >> 2)
                struct.pack_into("<H", self.buf, pos, hw)
            elif kind == "b_cond":
                diff = taddr - pc
                assert diff % 2 == 0 and -256 <= diff <= 254, (
                    f"b_cond out of range: {target} diff={diff}"
                )
                imm8 = (diff >> 1) & 0xFF
                hw = 0xD000 | (extra << 8) | imm8
                struct.pack_into("<H", self.buf, pos, hw)
            elif kind == "b":
                diff = taddr - pc
                assert diff % 2 == 0 and -2048 <= diff <= 2046, (
                    f"b out of range: {target} diff={diff}"
                )
                imm11 = (diff >> 1) & 0x7FF
                hw = 0xE000 | imm11
                struct.pack_into("<H", self.buf, pos, hw)
        return bytes(self.buf)


COND_EQ, COND_NE, COND_HS, COND_LO = 0x0, 0x1, 0x2, 0x3
COND_GE, COND_LT, COND_GT, COND_LE = 0xA, 0xB, 0xC, 0xD


def build_blob() -> dict:
    a = ThumbAsm(CODE_BASE)

    # =========================================================================
    # 1. midi_cc_handler(r0=port, r1=src_idx, r2=channel, r3=cc_num, [sp]=val)
    # =========================================================================
    a.label("midi_cc_handler")
    a.push([4, 5, 6, 7], lr=False)     # 16 bytes pushed (8-byte aligned) -> cc_val at [sp, #16]
    a.ldr_lit(4, BASE_ADDR)            # r4 = &PATCH_CFG
    a.ldrb_imm(5, 4, 1)                # r5 = cfg.flags
    a.tst_imm_w(5, 0x01)               # midi_en?
    a.b_cond(COND_EQ, "midi_ret")

    a.tst_imm_w(5, 0x08)               # midi_omni?
    a.b_cond(COND_NE, "midi_dispatch")

    # Respect pedal MIDI settings: EXTCTRL==0, SRC==r1, (CH==0 || CH==r2)
    a.ldr_lit(6, ADDR_MIDI_SRC)        # r6 = 0x20000010
    a.ldrb_imm(7, 6, 3)                # DAT_20000013 (EXT CTRL)
    a.cmp_imm(7, 0)
    a.b_cond(COND_NE, "midi_ret")
    a.ldrb_imm(7, 6, 0)                # DAT_20000010 (SOURCE)
    a.cmp_reg(7, 1)
    a.b_cond(COND_NE, "midi_ret")
    a.ldrb_imm(7, 6, 1)                # DAT_20000011 (CHANNEL)
    a.cmp_imm(7, 0)
    a.b_cond(COND_EQ, "midi_dispatch")
    a.cmp_reg(7, 2)
    a.b_cond(COND_NE, "midi_ret")

    a.label("midi_dispatch")
    a.ldr_sp(5, 16)                    # r5 = cc_val (5th arg)
    a.ands_imm_w(5, 5, 0x7F)           # r5 = cc_val & 0x7F
    a.ldr_lit(6, ADDR_LUT)             # r6 = LUT
    a.lsls_imm(7, 5, 1)                # r7 = val * 2
    a.ldrh_reg(6, 6, 7)                # r6 = gain = LUT[val]
    a.ldr_lit(7, ADDR_MIXER_A)         # r7 = 0x200031FE (Loop A); +2 = Loop B

    # Check cc_both
    a.ldrb_imm(0, 4, 2)                # r0 = cfg.cc_both
    a.cmp_reg(3, 0)
    a.b_cond(COND_NE, "midi_chk_a")
    a.strh_imm(6, 7, 0)                # Loop A = gain
    a.strh_imm(6, 7, 2)                # Loop B = gain
    a.movs_imm(1, 3)                   # sync mask: both A (bit0) & B (bit1)
    a.b("midi_sync_state")

    a.label("midi_chk_a")
    a.ldrb_imm(0, 4, 3)                # r0 = cfg.cc_loop_a
    a.cmp_reg(3, 0)
    a.b_cond(COND_NE, "midi_chk_b")
    a.strh_imm(6, 7, 0)                # Loop A = gain
    a.movs_imm(1, 1)                   # sync mask: A only
    a.b("midi_sync_state")

    a.label("midi_chk_b")
    a.ldrb_imm(0, 4, 4)                # r0 = cfg.cc_loop_b
    a.cmp_reg(3, 0)
    a.b_cond(COND_NE, "midi_ret")
    a.strh_imm(6, 7, 2)                # Loop B = gain
    a.movs_imm(1, 2)                   # sync mask: B only

    # Sync OCRAM state vol_step_a / vol_step_b (lazy-init both to cfg.init_vol if unset)
    a.label("midi_sync_state")
    a.ldr_lit(0, STATE_ADDR)
    a.ldr_lit(2, STATE_MAGIC)
    a.ldr_imm(3, 0, 0)
    a.cmp_reg(3, 2)
    a.b_cond(COND_EQ, "midi_st_ready")
    a.str_imm(2, 0, 0)                 # state.magic = STATE_MAGIC
    a.ldrb_imm(3, 4, 6)                # cfg.init_vol
    a.ands_imm_w(3, 3, 0x7F)
    a.strb_imm(3, 0, 4)                # state.vol_step_a = init_vol
    a.strb_imm(3, 0, 6)                # state.vol_step_b = init_vol
    a.movs_imm(3, 0)
    a.strb_imm(3, 0, 5)                # state.osd_active = 0

    a.label("midi_st_ready")
    a.tst_imm_w(1, 1)                  # update vol_step_a?
    a.b_cond(COND_EQ, "midi_st_chk_b")
    a.strb_imm(5, 0, 4)                # state.vol_step_a = val
    a.label("midi_st_chk_b")
    a.tst_imm_w(1, 2)                  # update vol_step_b?
    a.b_cond(COND_EQ, "midi_ret")
    a.strb_imm(5, 0, 6)                # state.vol_step_b = val

    a.label("midi_ret")
    a.movs_imm(0, 0)
    a.pop([4, 5, 6, 7], pc=False)
    a.bx(14)                           # bx lr

    # =========================================================================
    # 2. enc_handler(r0=page, r1=delta) — CPagePerformance::vtable[8]
    # =========================================================================
    a.align4()
    a.label("enc_handler")
    a.push([3, 4, 5, 6, 7], lr=True)   # 24 bytes pushed (8-byte AAPCS aligned!)
    a.mov_reg(4, 0)                    # r4 = page
    a.ldr_lit(5, BASE_ADDR)            # r5 = &PATCH_CFG
    a.ldrb_imm(6, 5, 1)                # r6 = cfg.flags
    a.tst_imm_w(6, 0x02)               # enc_en?
    a.b_cond(COND_NE, "enc_enabled")
    a.b("enc_ret")

    a.label("enc_enabled")
    # Check/lazy-init RAM state
    a.ldr_lit(7, STATE_ADDR)           # r7 = &STATE
    a.ldr_imm(0, 7, 0)                 # state.magic
    a.ldr_lit(2, STATE_MAGIC)
    a.cmp_reg(0, 2)
    a.b_cond(COND_EQ, "enc_inited")
    a.str_imm(2, 7, 0)                 # state.magic = STATE_MAGIC
    a.ldrb_imm(0, 5, 6)                # cfg.init_vol
    a.ands_imm_w(0, 0, 0x7F)
    a.strb_imm(0, 7, 4)                # state.vol_step_a
    a.strb_imm(0, 7, 6)                # state.vol_step_b
    a.movs_imm(0, 0)
    a.strb_imm(0, 7, 5)                # state.osd_active = 0

    a.label("enc_inited")
    # Optional invert
    a.tst_imm_w(6, 0x10)               # enc_invert?
    a.b_cond(COND_EQ, "enc_no_inv")
    a.rsbs_0(1, 1)                     # delta = -delta
    a.label("enc_no_inv")

    # r1 = delta * cfg.enc_step (after this, r5 is free for target_mode: 0=Both, 1=A, 2=B)
    a.ldrb_imm(2, 5, 5)                # r2 = cfg.enc_step
    a.muls(1, 2)                       # r1 = delta * enc_step

    a.movs_imm(5, 0)                   # target_mode = 0 (Both Loops)
    a.tst_imm_w(6, 0x20)               # cfg.flags & enc_active_track?
    a.b_cond(COND_EQ, "enc_load_a")

    # Active-Track Mode: dereference CParameter* DAT_200032e8 -> *(u8*)(ptr + 4) (0=A, 1=B)
    a.ldr_lit(0, ADDR_ACTIVE_TRACK_PTR)
    a.ldr_imm(0, 0, 0)                 # r0 = *(u32*)0x200032E8 (CParameter*)
    a.cmp_imm(0, 0)                    # null guard -> Track A
    a.b_cond(COND_EQ, "enc_sel_a")
    a.ldrb_imm(0, 0, 4)                # r0 = *(u8*)(ptr + 4) (0=Track A, 1=Track B)
    a.cmp_imm(0, 0)
    a.b_cond(COND_EQ, "enc_sel_a")
    a.movs_imm(5, 2)                   # target_mode = 2 (Track B)
    a.ldrb_imm(0, 7, 6)                # r0 = state.vol_step_b
    a.b("enc_apply_delta")

    a.label("enc_sel_a")
    a.movs_imm(5, 1)                   # target_mode = 1 (Track A)
    a.label("enc_load_a")
    a.ldrb_imm(0, 7, 4)                # r0 = state.vol_step_a

    # new_vol = clamp(vol_step + delta * enc_step, 0, 127)
    a.label("enc_apply_delta")
    a.adds_reg(0, 0, 1)                # r0 = new_vol (signed)
    a.cmp_imm(0, 0)
    a.b_cond(COND_GE, "enc_chk_max")
    a.movs_imm(0, 0)
    a.label("enc_chk_max")
    a.cmp_imm(0, 127)
    a.b_cond(COND_LE, "enc_store")
    a.movs_imm(0, 127)

    a.label("enc_store")
    a.ldr_lit(1, ADDR_LUT)
    a.lsls_imm(2, 0, 1)
    a.ldrh_reg(1, 1, 2)                # r1 = LUT[new_vol]
    a.ldr_lit(2, ADDR_MIXER_A)
    a.cmp_imm(5, 1)
    a.b_cond(COND_EQ, "enc_write_a")
    a.cmp_imm(5, 2)
    a.b_cond(COND_EQ, "enc_write_b")
    # target_mode == 0: Both Loops
    a.strb_imm(0, 7, 4)                # state.vol_step_a = new_vol
    a.strb_imm(0, 7, 6)                # state.vol_step_b = new_vol
    a.strh_imm(1, 2, 0)                # Loop A = gain
    a.strh_imm(1, 2, 2)                # Loop B = gain
    a.b("enc_chk_osd")

    a.label("enc_write_a")
    a.strb_imm(0, 7, 4)                # state.vol_step_a = new_vol
    a.strh_imm(1, 2, 0)                # Loop A = gain
    a.b("enc_chk_osd")

    a.label("enc_write_b")
    a.strb_imm(0, 7, 6)                # state.vol_step_b = new_vol
    a.strh_imm(1, 2, 2)                # Loop B = gain

    # Optional OSD banner ("LOOP VOL XXX%" / "TRK A XXX%" / "TRK B XXX%")
    a.label("enc_chk_osd")
    a.tst_imm_w(6, 0x04)               # osd_en?
    a.b_cond(COND_NE, "enc_do_osd")
    a.b("enc_ret")

    a.label("enc_do_osd")
    # pct = (new_vol * 100 + 63) / 127  -> r0 in 0..100
    a.movs_imm(1, 100)
    a.muls(0, 1)
    a.adds_imm8(0, 63)
    a.movs_imm(1, 127)
    a.udiv(0, 0, 1)                    # r0 = pct (0..100)

    # r6 = page + 0xD90; store *(page + 0xD7C) = r6 before advancing r6 to digit slot
    a.addw_imm12(6, 4, 0xD90)
    a.str_w_imm12(6, 4, 0xD7C)

    a.cmp_imm(5, 0)
    a.b_cond(COND_NE, "osd_pfx_trk")
    # Prefix: "LOOP VOL " (9 bytes)
    a.ldr_lit(1, 0x504F4F4C)           # "LOOP"
    a.str_imm(1, 6, 0)
    a.ldr_lit(1, 0x4C4F5620)           # " VOL"
    a.str_imm(1, 6, 4)
    a.movs_imm(1, 0x20)                # ' '
    a.strb_imm(1, 6, 8)
    a.adds_imm8(6, 9)                  # r6 -> digit slot
    a.b("osd_fmt_digits")

    # Prefix: "TRK A " or "TRK B " (6 bytes)
    a.label("osd_pfx_trk")
    a.ldr_lit(1, 0x204B5254)           # "TRK "
    a.str_imm(1, 6, 0)
    a.movs_imm(1, 0x41)                # 'A'
    a.cmp_imm(5, 1)
    a.b_cond(COND_EQ, "osd_trk_ch")
    a.movs_imm(1, 0x42)                # 'B'
    a.label("osd_trk_ch")
    a.strb_imm(1, 6, 4)
    a.movs_imm(1, 0x20)                # ' '
    a.strb_imm(1, 6, 5)
    a.adds_imm8(6, 6)                  # r6 -> digit slot

    # Format 3-char right-aligned percentage + "%\0" at [r6 + 0..4]
    a.label("osd_fmt_digits")
    # Hundreds digit (r6[0])
    a.movs_imm(2, 100)
    a.udiv(1, 0, 2)                    # r1 = pct / 100 (0 or 1)
    a.muls(2, 1)                       # r2 = hundreds * 100
    a.subs_reg(0, 0, 2)                # r0 = pct % 100
    a.cmp_imm(1, 0)
    a.b_cond(COND_NE, "osd_h_dig")
    a.movs_imm(3, 0x20)                # ' '
    a.b("osd_h_st")
    a.label("osd_h_dig")
    a.adds_imm3(3, 1, 0)
    a.adds_imm8(3, 0x30)               # '1'
    a.label("osd_h_st")
    a.strb_imm(3, 6, 0)

    # Tens digit (r6[1])
    a.movs_imm(2, 10)
    a.udiv(3, 0, 2)                    # r3 = rem / 10
    a.muls(2, 3)                       # r2 = tens * 10
    a.subs_reg(0, 0, 2)                # r0 = ones (0..9)
    a.cmp_imm(1, 0)                    # if hundreds != 0, print '0'
    a.b_cond(COND_NE, "osd_t_dig")
    a.cmp_imm(3, 0)
    a.b_cond(COND_NE, "osd_t_dig")
    a.movs_imm(2, 0x20)                # ' '
    a.b("osd_t_st")
    a.label("osd_t_dig")
    a.adds_imm3(2, 3, 0)
    a.adds_imm8(2, 0x30)
    a.label("osd_t_st")
    a.strb_imm(2, 6, 1)

    # Ones digit (r6[2]), '%' (r6[3]), '\0' (r6[4])
    a.adds_imm8(0, 0x30)
    a.strb_imm(0, 6, 2)
    a.movs_imm(0, 0x25)                # '%'
    a.strb_imm(0, 6, 3)
    a.movs_imm(0, 0)
    a.strb_imm(0, 6, 4)

    # Show banner: FUN_20217428(page, 1)
    a.mov_reg(0, 4)
    a.movs_imm(1, 1)
    a.ldr_lit(3, ADDR_SHOW_BANNER)
    a.blx(3)

    # Redraw label: FUN_202200d8(*(page + 0xD78))
    a.ldr_w_imm12(0, 4, 0xD78)
    a.ldr_lit(3, ADDR_INVALIDATE)
    a.blx(3)

    # Record OSD active + start tick
    a.movs_imm(0, 1)
    a.strb_imm(0, 7, 5)                # state.osd_active = 1
    a.ldr_lit(1, ADDR_TIMER)
    a.ldr_imm(0, 1, 0)                 # *0x401EC024
    a.str_imm(0, 7, 8)                 # state.osd_start = tick

    a.label("enc_ret")
    a.movs_imm(0, 1)
    a.pop([3, 4, 5, 6, 7], pc=True)

    # =========================================================================
    # 3. tick_handler(r0=page) — CPagePerformance::vtable[5]
    # =========================================================================
    a.align4()
    a.label("tick_handler")
    a.push([3, 4, 5, 6, 7], lr=True)   # 24 bytes pushed (8-byte AAPCS aligned!)
    a.mov_reg(4, 0)                    # r4 = page
    a.ldr_lit(5, BASE_ADDR)            # r5 = &PATCH_CFG
    a.ldr_lit(7, STATE_ADDR)           # r7 = &STATE

    # Lazy-init boot default volume on first tick
    a.ldr_imm(0, 7, 0)
    a.ldr_lit(1, STATE_MAGIC)
    a.cmp_reg(0, 1)
    a.b_cond(COND_EQ, "tick_chk_osd")
    a.str_imm(1, 7, 0)                 # state.magic = STATE_MAGIC
    a.ldrb_imm(0, 5, 6)                # cfg.init_vol
    a.ands_imm_w(0, 0, 0x7F)
    a.strb_imm(0, 7, 4)                # state.vol_step_a = init_vol
    a.strb_imm(0, 7, 6)                # state.vol_step_b = init_vol
    a.movs_imm(1, 0)
    a.strb_imm(1, 7, 5)                # state.osd_active = 0
    a.ldr_lit(1, ADDR_LUT)
    a.lsls_imm(2, 0, 1)
    a.ldrh_reg(1, 1, 2)
    a.ldr_lit(2, ADDR_MIXER_A)
    a.strh_imm(1, 2, 0)                # Loop A = LUT[init_vol]
    a.strh_imm(1, 2, 2)                # Loop B = LUT[init_vol]

    a.label("tick_chk_osd")
    a.ldrb_imm(0, 7, 5)                # state.osd_active
    a.cmp_imm(0, 0)
    a.b_cond(COND_EQ, "tick_orig")

    # elapsed = *0x401EC024 - state.osd_start
    a.ldr_lit(1, ADDR_TIMER)
    a.ldr_imm(0, 1, 0)
    a.ldr_imm(1, 7, 8)
    a.subs_reg(0, 0, 1)                # r0 = elapsed

    # timeout = (*ADDR_SYSCLK / 8000) * (cfg.osd_secs * 1000)
    #         = (*ADDR_SYSCLK / 8) * cfg.osd_secs  (exact same scale!)
    a.ldr_lit(2, ADDR_SYSCLK)
    a.ldr_imm(1, 2, 0)
    a.movs_imm(2, 8)
    a.udiv(1, 1, 2)                    # r1 = ticks per second
    a.ldrb_imm(2, 5, 7)                # r2 = cfg.osd_secs
    a.cmp_imm(2, 0)
    a.b_cond(COND_NE, "tick_mul")
    a.movs_imm(2, 2)
    a.label("tick_mul")
    a.muls(1, 2)                       # r1 = timeout ticks

    a.cmp_reg(0, 1)
    a.b_cond(COND_LO, "tick_keep_osd")

    # Auto-hide OSD banner once timeout expires
    a.movs_imm(0, 0)
    a.strb_imm(0, 7, 5)                # state.osd_active = 0
    a.mov_reg(0, 4)                    # r0 = page
    a.movs_imm(1, 0)                   # show = 0
    a.ldr_lit(3, ADDR_SHOW_BANNER)
    a.blx(3)
    a.b("tick_orig")

    # While elapsed < timeout, keep banner visible (overrides FUN_2021a3c0's 10-frame hide before LCD draw!)
    a.label("tick_keep_osd")
    a.mov_reg(0, 4)                    # r0 = page
    a.movs_imm(1, 1)                   # show = 1
    a.ldr_lit(3, ADDR_SHOW_BANNER)
    a.blx(3)

    a.label("tick_orig")
    a.mov_reg(0, 4)                    # r0 = page
    a.ldr_lit(3, ADDR_ORIG_TICK)
    a.blx(3)                           # call original CPagePerformance::tick(page)
    a.pop([3, 4, 5, 6, 7], pc=True)

    # Emit literal pool
    a.emit_literals()
    code = a.finalize()

    return {
        "base_addr": BASE_ADDR,
        "code_base": CODE_BASE,
        "code_len": len(code),
        "total_len": CFG_SIZE + len(code),
        "symbols": {
            "midi_cc_handler": a.labels["midi_cc_handler"],
            "enc_handler": a.labels["enc_handler"],
            "tick_handler": a.labels["tick_handler"],
            "literals_start": a.labels[a.literals[0][0]],
        },
        "code_hex": code.hex(),
    }


def main() -> None:
    info = build_blob()
    code = bytes.fromhex(info["code_hex"])
    lit_off = info["symbols"]["literals_start"] - CODE_BASE

    print(f"Total cave usage: {info['total_len']} / 972 bytes")
    for k, v in info["symbols"].items():
        print(f"  {k:18s}: 0x{v:08X} (Thumb: 0x{v|1:08X})")

    # Capstone verification of ALL instructions up to literals_start
    md = capstone.Cs(capstone.CS_ARCH_ARM, capstone.CS_MODE_THUMB)
    insns = list(md.disasm(code[:lit_off], CODE_BASE))
    covered = sum(i.size for i in insns)
    assert covered == lit_off, f"Disassembly gap! covered={covered}, expected={lit_off}"
    print(f"\nCapstone verified {len(insns)} instructions ({covered} bytes, ZERO gaps):")
    for i in insns:
        print(f"  0x{i.address:08X}: {i.bytes.hex():10s} {i.mnemonic:8s} {i.op_str}")

    print("\nLiteral pool:")
    for off in range(lit_off, len(code), 4):
        val = struct.unpack_from("<I", code, off)[0]
        print(f"  0x{CODE_BASE + off:08X}: 0x{val:08X}")

    print("\nJSON summary:")
    print(json.dumps(info, indent=2))


if __name__ == "__main__":
    main()

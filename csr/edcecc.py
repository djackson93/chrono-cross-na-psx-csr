"""CD-ROM Mode 2 Form 1 EDC/ECC, needed for every sector we change.
Same algorithm as ECM / cdrdao; checked against 304 untouched sectors of disc 1."""
# CD-ROM Mode 2 Form 1 EDC/ECC (same algorithm as ECM/cdrdao)
ecc_f = [0]*256; ecc_b = [0]*256; edc_lut = [0]*256
for i in range(256):
    j = (i << 1) ^ (0x11D if i & 0x80 else 0)
    ecc_f[i] = j & 0xFF; ecc_b[i ^ j] = i
    edc = i
    for _ in range(8): edc = (edc >> 1) ^ (0xD8018001 if edc & 1 else 0)
    edc_lut[i] = edc
def edc_compute(buf):
    edc = 0
    for b in buf: edc = (edc >> 8) ^ edc_lut[(edc ^ b) & 0xFF]
    return edc
def ecc_compute_block(src, major_count, minor_count, major_mult, minor_inc):
    size = major_count * minor_count; out = bytearray(major_count * 2)
    for major in range(major_count):
        index = (major >> 1) * major_mult + (major & 1)
        ecc_a = 0; ecc_b2 = 0
        for minor in range(minor_count):
            temp = src[index]
            index += minor_inc
            if index >= size: index -= size
            ecc_a ^= temp; ecc_b2 ^= temp; ecc_a = ecc_f[ecc_a]
        ecc_a = ecc_b[ecc_f[ecc_a] ^ ecc_b2]
        out[major] = ecc_a; out[major + major_count] = ecc_a ^ ecc_b2
    return out
def fix_mode2_form1(sec):
    sec = bytearray(sec)
    edc = edc_compute(sec[16:2072])
    sec[2072:2076] = edc.to_bytes(4, 'little')
    # ECC over 12..2075 + P, with the 4-byte header zeroed (mode 2)
    hdr = sec[12:16]; sec[12:16] = b'\0\0\0\0'
    p = ecc_compute_block(sec[12:12 + 2064], 86, 24, 2, 86)
    sec[2076:2076 + 172] = p
    q = ecc_compute_block(sec[12:12 + 2236], 52, 43, 86, 88)
    sec[2248:2248 + 104] = q
    sec[12:16] = hdr
    return bytes(sec)

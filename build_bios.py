#!/usr/bin/env python3
"""Offline, narrowly scoped Dell Inspiron 3515 SPI-repair image builder.

No downloads, code execution from firmware, hardware writes, or network access.
Only the exact 1.28.0 -> 1.39.0 layout investigated in the reported case is accepted.
Inputs and output contain private device information; never upload them publicly.
"""
import argparse
import hashlib
import os
from pathlib import Path
import re
import struct
import sys
import zlib

SIZE = 0x1000000
SIG = b"$_IFLASH_BIOSIMG"
# SHA-256 of the 16 MiB payload extracted independently from both 1.39.0
# packages in the successful repair. Not a Dell-published package checksum.
PAYLOAD_SHA256 = "f8cb4bbeadb6808bddc45a26f6ab5defc16f606406006bc147d7a5587e6bafca"
MODEL_OFFSET = 0xC89027
VERSION_OFFSET = 0xC8900E
PRESERVE = (
    (0x000000, 0x001000, "factory identity"),
    (0x041000, 0x061000, "PSP nonvolatile data (fTPM-related)"),
    (0xC8A000, 0xC8B000, "OEM Windows activation data, if present"),
)
DIRECTORIES = (
    (0x063000, b"$PSP", 20),
    (0x126000, b"$BHD", 14),
    (0x13E000, b"$PL2", 29),
    (0x460000, b"$BL2", 25),
)
FV_OFFSETS = (0x48B000, 0xC2D000, 0xC8B000, 0xCD7008, 0xD00000)


class BuildError(Exception):
    pass


def require(condition, message):
    if not condition:
        raise BuildError(message)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def region_is_erased(data):
    return data == b"\xff" * len(data)


def extract_payload(path):
    data = path.read_bytes()
    require(data[:2] == b"MZ", f"{path.name}: not a PE firmware package")
    positions = [m.start() for m in re.finditer(re.escape(SIG), data)]
    matching = []
    for pos in positions:
        if pos + 24 > len(data):
            continue
        full, used = struct.unpack_from("<II", data, pos + 16)
        if used == SIZE and full == SIZE + 8 and pos + 24 + full <= len(data):
            blob = data[pos + 24 : pos + 24 + used]
            if digest(blob) == PAYLOAD_SHA256:
                matching.append(blob)
    require(len(matching) == 1,
            f"{path.name}: exact expected 1.39.0 payload not found uniquely; stop")
    return matching[0]


def check_layout(data, version):
    require(len(data) == SIZE, "Flash dump must be exactly 16,777,216 bytes")
    require(data[0xC89000:0xC89005] == b"$BVDT" and
            data[MODEL_OFFSET:MODEL_OFFSET + 13] == b"Inspiron 3515",
            "Unsupported board/model marker; stop")
    require(data[VERSION_OFFSET:VERSION_OFFSET + 6] == version,
            "Unsupported source BIOS version; this builder only covers 1.28.0 -> 1.39.0")
    require(data[0x20000:0x20004] == b"\xaa\x55\xaa\x55",
            "Unexpected AMD firmware entry table location")
    for off, signature, count in DIRECTORIES:
        require(data[off:off+4] == signature and
                struct.unpack_from("<I", data, off+8)[0] == count,
                f"Unexpected AMD directory layout at 0x{off:X}")
    # Bind the preserved PSP NV and clean APOB positions to their directory entries.
    pl2 = [struct.unpack_from("<IIQ", data, 0x13E010 + 16*i) for i in range(29)]
    bl2 = [struct.unpack_from("<IIQQ", data, 0x460010 + 24*i) for i in range(25)]
    require((0x00040004, 0x20000, 0x41000) in pl2,
            "PSP NV location or size differs")
    require((0x20000063, 0x10000, 0x465000, 0xFFFFFFFFFFFFFFFF) in bl2,
            "APOB location or size differs")
    require((0x2050006D, 0x1000, 0, 0xFFFFFFFFFFFFFFFF) in bl2 and
            (0x2020006D, 0x1000, 0xC8A000, 0xFFFFFFFFFFFFFFFF) in bl2,
            "OEM storage locations differ")
    for off in FV_OFFSETS:
        require(data[off+40:off+44] == b"_FVH", f"Missing firmware volume at 0x{off:X}")
        size = struct.unpack_from("<Q", data, off+32)[0]
        hlen = struct.unpack_from("<H", data, off+48)[0]
        require(56 <= hlen <= size <= SIZE-off and hlen % 2 == 0,
                f"Invalid firmware volume header at 0x{off:X}")
        require(sum(struct.unpack_from("<" + "H"*(hlen//2), data, off)) % 65536 == 0,
                f"Firmware volume header checksum failed at 0x{off:X}")


def build(args):
    p1, p2 = args.dump1, args.dump2
    require(not os.path.samefile(p1, p2), "Supply two separate reads, not the same file")
    old = p1.read_bytes()
    second = p2.read_bytes()
    require(len(old) == SIZE and len(second) == SIZE, "Both dumps must be 16 MiB")
    require(old == second, "The two dump files differ. Do not erase or program the chip.")
    check_layout(old, b"1.28.0")
    # Reject missing/unexpected identity data; never print it.
    require(re.fullmatch(rb"[A-Z0-9]{7}", old[0x30:0x37]) is not None,
            "Expected Service Tag field is absent or has an unfamiliar format")
    for off in (0x41000, 0x51000):
        slot = old[off:off+0x10000]
        require(region_is_erased(slot) or slot[:4] == b"NVx2",
                "Unexpected PSP NV slot format; stop")
    oa3 = old[0xC8A000:0xC8B000]
    require(region_is_erased(oa3) or
            (oa3[:20] == struct.pack("<IIIII", 1, 0, 1, 0, 29) and
             re.fullmatch(rb"[A-Z0-9]{5}(?:-[A-Z0-9]{5}){4}", oa3[20:49]) is not None),
            "Unexpected OEM activation sector format; stop")

    a = extract_payload(args.exe)
    b = extract_payload(args.rcv)
    require(a == b, "The EXE and RCV payloads do not match")
    check_layout(a, b"1.39.0")
    for start, end, label in PRESERVE:
        require(region_is_erased(a[start:end]), f"Target area is not blank: {label}")
    require(region_is_erased(a[0x465000:0x475000]), "Expected clean APOB data missing")

    out = bytearray(a)
    for start, end, _ in PRESERVE:
        out[start:end] = old[start:end]
    result = bytes(out)
    check_layout(result, b"1.39.0")
    cursor = 0
    for start, end, label in PRESERVE:
        require(result[cursor:start] == a[cursor:start], "Firmware code changed unexpectedly")
        require(result[start:end] == old[start:end], f"Preservation check failed: {label}")
        cursor = end
    require(result[cursor:] == a[cursor:], "Firmware code changed unexpectedly")
    require(region_is_erased(result[0x465000:0x475000]), "APOB check failed")

    # Exclusive creation: never overwrite a backup or an existing output.
    with args.output.open("xb") as f:
        f.write(result)
    require(args.output.read_bytes() == result, "Output read-back failed")
    print("\nSUCCESS: new image generated locally; no hardware was written.")
    print(f"Output: {args.output}")
    print(f"Size: {len(result):,} bytes")
    print(f"CRC32: {zlib.crc32(result):08X}")
    print(f"SHA-256: {digest(result)}")
    print("Keep the output and original dumps PRIVATE.")
    print("This is an experimental manual recovery, not a validated Dell update.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dump1", type=Path, default=Path("read1.bin"))
    parser.add_argument("--dump2", type=Path, default=Path("read2.bin"))
    parser.add_argument("--exe", type=Path, default=Path("Inspiron_3515_1.39.0.exe"))
    parser.add_argument("--rcv", type=Path, default=Path("BIOS_IMG.rcv"))
    parser.add_argument("--output", type=Path, default=Path("Inspiron3515_1.39.0_PRIVATE.bin"))
    args = parser.parse_args()
    try:
        build(args)
    except (BuildError, OSError, struct.error) as exc:
        print(f"STOP: {exc}", file=sys.stderr)
        print("No confirmed usable image. Never erase/program based on a failed build.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())

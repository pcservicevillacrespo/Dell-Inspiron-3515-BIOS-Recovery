# Dell Inspiron 15 3515 — SPI BIOS recovery (1.28.0 → 1.39.0)

**Experimental repair; confirmed on one laptop only. Not a Dell-approved tool or a universal fix.**

## Case

The laptop originally entered BIOS, detected its SSD, but reported “Windows Boot Manager has been blocked by the current security policy.” Secure Boot settings did not persist. After a forced reset it failed POST, with three amber flashes followed by one white (3,1). Dell's diagnostic reference associates 3,1 with CMOS/RTC battery problems; this particular board had no separate visible RTC battery. Clearing only APOB did not fix it.

What worked was constructing a complete 16 MiB SPI image from Dell BIOS **1.39.0**, transplanting three device-specific data ranges from its own **1.28.0** backup, and programming and verifying the chip. It POSTed and resumed Windows Update. This does not establish the underlying cause or show that every 3,1 error is a firmware problem.

## Before attempting

Only perform on an owned/authorized computer, if competent with SPI flash programming. A failed write or wrong voltage/image may permanently damage the board. Do not use to bypass passwords. Have any BitLocker recovery key available; never clear the TPM. BIOS settings and boot variables may reset. If possible, try the official recovery procedure first (Ctrl+Esc, using Dell's recovery file); diagnose the RTC power supply if appropriate.

- The ONLY configuration covered by this builder is an Inspiron 3515 with the same flash layout and source BIOS 1.28.0. Other layouts/versions/models are intentionally refused.
- The chip used was Winbond W25Q128FW (128 Mbit = 16 MiB; nominal 1.8 V, operating supply 1.65–1.95 V). Read the marking on your own chip. Check both power and logic voltage. A CH341A needs the appropriate level-translating adapter for this part; a VCC measurement alone is insufficient.
- Use a compatible programmer, clip or socket, another computer, and Python 3 (no additional dependencies).
- Download both Dell 1.39.0 files directly from Dell: https://www.dell.com/support/home/en-us/product-support/product/inspiron-15-3515-laptop/drivers (BIOS category; older releases if necessary). Check Dell's published hashes and EXE signature if available.

## Step 1 — Back up

1. Back up accessible SSD data. Power off, disconnect AC and the main battery. Isolate any other board power source per service manual. Never supply laptop power while the programmer is attached.
2. With the programmer unplugged from USB, connect the correct voltage/logic adapter and clip, checking pin 1 and connections. Then plug the programmer into USB.
3. Identify the exact physical SPI device in your programming software.
4. Read the entire chip into `read1.bin`; make a second independent read into `read2.bin`. Both must be exactly 16,777,216 bytes and identical. Copying a single file twice is not a second physical read.
5. Save copies of the originals securely. If reads disagree, STOP before erasing. Resolve contact/power/logic issues, or have a qualified technician read the device out of circuit.

## Step 2 — Build the image locally

Extract this ZIP. Put four files beside the script:

- `read1.bin`
- `read2.bin`
- `Inspiron_3515_1.39.0.exe`
- `BIOS_IMG.rcv` (rename the 1.39.0 RCV if necessary)

Install Python 3 from https://www.python.org/downloads/. On Windows, double-click `BUILD_WINDOWS.bat`, or run:

```
python build_bios.py
```

On Linux/macOS use `python3 build_bios.py`. Run with `--help` for custom input paths.

SUCCESS produces `Inspiron3515_1.39.0_PRIVATE.bin` and prints its 16,777,216-byte size, CRC32 and SHA-256. Record the CRC32; it differs by device. STOP means there is no confirmed usable output: do not erase or write the chip. No network access or automated hardware writing is performed. Existing output files are never overwritten.

### Technical details

The Insyde `$_IFLASH_BIOSIMG` component in both Dell packages contained identical 16 MiB payloads. The observed payload SHA-256 (not a Dell-published package hash) is:

```
f8cb4bbeadb6808bddc45a26f6ab5defc16f606406006bc147d7a5587e6bafca
```

The builder verifies the exact target payload, model and version markers, AMD directory layout, and UEFI volume header checksums. It copies these ranges from the owner's own verified backup (end offset excluded):

| Start | End | Observed/inferred purpose |
|---|---|---|
| 0x000000 | 0x001000 | Factory identity, including Service Tag |
| 0x041000 | 0x061000 | PSP nonvolatile data (fTPM-related) |
| 0xC8A000 | 0xC8B000 | OEM Windows activation data, if present |

Everything else remains identical to Dell's new payload, including initial UEFI variable stores and empty APOB data (0x465000–0x475000). The signed firmware code is not patched; this is not full cryptographic validation of the modified image or a guarantee that all device-specific data will be retained. BitLocker may still demand a recovery key.

The builder was tested to regenerate the exact same bytes as the image that restored operation on the repaired unit. It has NOT been tested on other units.

## Step 3 — Program and verify

1. Keep laptop power disconnected. If the clip moved since reading, load the original dump and compare it with the chip again **before erasing**.
2. Load the generated BIN into the programming software, not the EXE or RCV. Check the exact size and the CRC32 printed by the builder. Comparing the new image against the still-original chip will naturally fail.
3. With the correct SPI device selected in AsProgrammer (or equivalent), remove SPI write protection only if needed, erase, blank-check, program, and verify. If using a combined operation, ensure final verification completes successfully.
4. If an operation fails, do not attempt to boot with a partial write. Correct communication issues; restore the original backup with verification if possible. Do not repeatedly flash unverified images.
5. After a complete successful verification, unplug USB from the programmer, remove the clip, reconnect the battery and AC adapter.

## Step 4 — Test

Power on normally. Allow time (up to five minutes was advised in the reported case); if Windows or BIOS is updating, leave power connected until it finishes. Do not force a reset. Check the BIOS version, Service Tag, detected SSD, UEFI boot, Windows activation, BitLocker and date/time. Run Dell diagnostics if appropriate; test a normal shutdown and restart.

If the unit still reports 3,1, stop flashing and investigate RTC supply/board faults. A firmware repair will not fix a damaged circuit.

## References

- Dell official BIOS Recovery: https://www.dell.com/support/kbdoc/en-us/000132453/how-to-recover-the-bios-on-a-dell-computer-or-tablet
- Dell Inspiron diagnostic indicators: https://www.dell.com/support/kbdoc/en-us/000140521/a-reference-guide-to-the-inspiron-notebook-diagnostic-indicators
- Winbond W25Q128FW data sheet (distributor mirror): https://media.digikey.com/pdf/Data%20Sheets/Winbond%20PDFs/W25Q128FW_Rev.K_May18%2C2017.pdf
- AMD PSP integration reference (coreboot): https://doc.coreboot.org/soc/amd/psp_integration.html
- Insyde flash format reference: https://github.com/platomav/BIOSUtilities/blob/main/biosutilities/insyde_ifd_extract.py

**Privacy: do not upload original dumps or generated BINs. They may contain device identifiers, activation data, TPM-related state and security settings. Only share this ZIP and instructions.**

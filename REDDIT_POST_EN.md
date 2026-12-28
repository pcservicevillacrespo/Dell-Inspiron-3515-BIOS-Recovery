# [SOLVED in my case] Dell Inspiron 15 3515 — 3 amber / 1 white after reset, no POST — BIOS SPI recovery

I repair laptops and wanted to document a case in case anyone else encounters it.

My Inspiron 3515 originally entered BIOS and detected the SSD, but Windows Boot Manager was blocked by the current security policy, and the Secure Boot settings wouldn't stick. After a forced reset, it stopped POSTing entirely and started blinking 3 amber / 1 white. The Caps Lock light stayed on, and the backlight tried to initialize.

Dell's documentation points to a CMOS/RTC battery error for the 3,1 code. My board had no separate visible CMOS coin cell. An experimental APOB-only repair via SPI didn't resolve it.

**What actually worked:**

- I backed up the 16 MB SPI flash (Winbond W25Q128FW, 1.8 V) with a CH341A and the proper level-translating adapter.
- The existing BIOS was 1.28.0. I downloaded Dell's 1.39.0 EXE and BIOS_IMG.rcv, extracted the identical 16 MB firmware payload, and preserved the factory identification, PSP NV and OEM activation data from my own dump.
- I manually programmed and verified the resulting image.
- It POSTed again and resumed Windows Update. The original Windows boot problem was no longer blocking that boot.

I'm sharing a small offline Python builder and bilingual instructions, not my personal BIN. The builder needs your own two matching SPI reads and official Dell 1.39.0 EXE + RCV. It intentionally accepts only the layout/version combination used for this repair and refuses unexpected inputs. The included instructions explain the process and electrical precautions.

**Read this before attempting:** this is an experimental last-resort fix verified on one laptop, not a universal solution for the 3,1 code. Try Dell's official BIOS recovery first where possible. Incorrect SPI voltage, firmware or writes can damage the laptop. If BitLocker is enabled, have the recovery key. Do not erase the chip without two reliable reads and a valid generated BIN. Never share your original dumps or generated BIN publicly.

Dell BIOS downloads: https://www.dell.com/support/home/en-us/product-support/product/inspiron-15-3515-laptop/drivers

Official BIOS recovery: https://www.dell.com/support/kbdoc/en-us/000132453/how-to-recover-the-bios-on-a-dell-computer-or-tablet

If you try this on the exact same model/layout, please report whether it worked.

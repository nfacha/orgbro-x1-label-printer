# ORGBRO X1 Bluetooth protocol

An unofficial description, worked out and checked
against a real X1 and a [published capture](https://github.com/HWMurxer/orgbro-x1-text-labels). Other firmware may differ.

How sure each part is:

- **printer**: seen on a real X1
- **capture**: matches the published traffic of the phone app
- **app**: read from the app's code only

## Connection

| | | |
|---|---|---|
| Link | Bluetooth Classic, Serial Port Profile (RFCOMM) | printer |
| Channel | 1 | printer |
| Service UUID | `00001101-0000-1000-8000-00805F9B34FB` | app |
| Bluetooth names | `X1`, `AP6` | `X1` printer, `AP6` app |

The X1 also shows up as a Bluetooth LE device. Windows may pair only that side and create no COM port. Connecting an
RFCOMM socket straight to channel 1 works anyway. Looking the service up by UUID failed in that case. (printer)

This project sends 255 bytes at a time with 30 ms in between. (printer) The app writes the whole job at once.

## Packets

```
64  CMD  SEQ  LEN_LO LEN_HI  PAYLOAD ...  CHECKSUM (4)  9B
```

| Field | |
|---|---|
| `SEQ` | Counts up per packet and wraps after `3F` |
| `LEN` | Payload length, little endian. The packet is `LEN + 10` bytes long. |
| `CHECKSUM` | `0x12345678` plus the sum of all other bytes of the packet, little endian |

The printer fills in the checksum in its replies. The app sends zeros there, and the printer accepts that. (printer)

Example, asking for the status: `64 10 00 00 00 00 00 00 00 9B`

## Commands

| CMD | Meaning | Payload | |
|---|---|---|---|
| `00` | Raster data | up to 288 bytes, which is 24 lines | printer |
| `02` | Feed forward | uint16, dots | printer |
| `03` | Go to a label gap | mode, then uint16 longest distance in dots | capture |
| `04` | Feed back | uint16, dots | printer |
| `09` | Density | 1 byte: 5 light, 9 medium, 13 dark | printer (9) |
| `0A` | Speed | 1 byte: 25 on the X1 | printer |
| `10` | Status | none | printer |
| `11` | Firmware version | none | capture |
| `12` | Serial number | none | capture |
| `72` | Read the tag of the label roll | `01` | capture |

Numbers are little endian. Modes of `03`: 2 before the first label, 0 between labels, 1 after the last one. The app always
uses 800 dots (100 mm) as the longest distance.

> [!WARNING]
> Do not experiment with `0B` and `0C` (firmware update) or `0D` (write the serial number). They can damage the printer.
> This project refuses to send them.

The app also knows `01` blank raster, `07` compressed raster, `08` auto-off time, `0F` paper size, `18` and `28` paper
type, `22` Bluetooth name, `29` clock, `31` power off and `50` to `52` print task control. None are needed to print.

## Raster

- 8 dots per mm. The head has 96 dots (12 mm), so a line is 12 bytes.
- The highest bit is the first dot of a line. 1 is black.
- Each line is one dot of paper movement, so text that runs along the tape is sent rotated by 90°.

## Die-cut labels

1. `0A` with 25, then `09` with the density
2. `03`, mode 2, distance 800
3. For each label:
   1. `02` to centre the print, or `04` if the number is negative:
      `int((1 - 1.021) * lines / 2 + int(8 * margin_mm - 8))` dots,
      where `margin_mm` is the blank space before the print area
   2. `00` packets with the raster
   3. `03`, distance 800, mode 1 after the last label and mode 0 after the others

A 14 x 40 mm label with 280 lines and a 2.5 mm margin gives the same commands as the capture:

```
0A 19 | 09 09 | 03 02 20 03 | 02 09 00 | raster | 03 01 20 03
```

## Continuous tape

1. `0A` with 25, then `09` with the density
2. `04` with 24 dots
3. For each label: `00` packets with the raster, then `02` with 72 dots
4. `02` with 24 dots

This was printed on a real X1 with 15 mm tape, with one label and with two.

## Status reply

The reply has command byte `FF`. Example from a real X1:

```
64 FF 01 08 00  EF 07 03 30 09 03 32 49  2F 5A 34 12  9B
```

| Payload byte | In the example | Meaning |
|---|---|---|
| 0-1 | `EF 07` | Raw battery voltage. The app uses raw x 3340 x 280 / 409600 as mV. |
| 2 | `03` | Flags, see below |
| 3 | `30` | Flags, see below |
| 4 | `09` | Density |
| 5 | `03` | Auto-off time |
| 6 | `32` | Speed |
| 7 | `49` | Battery percent, here 73. Inferred from its value falling with use. |

| Bit | Payload byte 2 | Payload byte 3 |
|---|---|---|
| 0 | On | Cover open |
| 1 | Bluetooth connected | Battery low |
| 2 | Charging | Too hot |
| 3 | Printing | Out of paper |
| 4 | Suspended | Printing allowed |
| 5 | USB busy | Paper valid |
| 6 | Bluetooth busy | Updating firmware |
| 7 | Motor out of sync | USB connected |

The flag names come from the app. Only "on", "Bluetooth connected", "printing allowed" and "paper valid" have been seen
set on a real printer.

During longer jobs the X1 may not answer status requests until it is done, so a missing answer is not an error.
(printer) The app treats a job as finished once "printing" is off.

The reply to `72` has command byte `73` and four payload bytes, which the app reads as paper type, width, length and
colour. (app)

## How the app prepares images

It scales the image to the print area, dithers picture areas with the Atkinson method and turns everything else, text
included, black or white at a grey level of 127.

## Unknown

- The payload layout of the replies to `11` and `12`
- How fast data can be sent before the printer falls behind
- Whether other printers from the same maker accept the same commands

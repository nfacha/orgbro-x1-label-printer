# Command line

Without a command, `x1print` opens the window. From source, `python -m x1print` is the same as `x1print`.

| Command | What it does |
|---|---|
| `x1print gui` | Opens the window |
| `x1print status` | Lists paired X1 printers and shows status and battery. Prints nothing. |
| `x1print fonts` | Lists the fonts you can use |
| `x1print ruler` | Prints a 40 x 12 mm test pattern with a border and 5 mm marks |
| `x1print print` | Prints text, images or both |
| `x1print --version` | Shows the version |

Add `-h` to a command for its options.

## Examples

```
x1print print --text "Winter clothes"
x1print print --text "Box 3\nCables" --font Arial --bold
x1print print --image shelf-1.png shelf-2.png shelf-3.png
x1print print --image logo.png --text "Fragile" --image-side right
x1print print --text "Sample" --label "14 x 40" --copies 5
x1print print --image photo.jpg --preview photo-preview.png
```

`--preview` saves the label as a PNG and does not contact the printer. With several images, the files are numbered.

## Options of `print`

At least one of `--text` and `--image` is needed.

| Option | Default | |
|---|---|---|
| `--text TEXT` | | `\n` starts a new line |
| `--image FILE ...` | | One label per image. Text is repeated on each. |
| `--label NAME` | `15 mm continuous` | See the table below |
| `--length MM` | automatic | Continuous tape only, up to 300 |
| `--font NAME` | Arial, Liberation Sans or DejaVu Sans | |
| `--size MM` | as large as fits | Text size |
| `--bold`, `--italic` | off | |
| `--align` | `center` | `left`, `center`, `right` |
| `--image-side` | `left` | `left` or `right` of the text |
| `--fit` | `fit` | `fit`, `fill`, `stretch`. Only for labels with a fixed length and no text. |
| `--rotate` | `auto` | `auto`, `0`, `90`, `180`, `270` |
| `--invert` | off | Swaps black and white in images |
| `--no-crop` | crops | Keeps white borders around images |
| `--keep-layout` | off | Does not enlarge text beside a QR code |
| `--no-dither` | dithers photos | Plain black and white |
| `--threshold` | `128` | 1 to 255. Higher prints more dots black. |
| `--brightness`, `--contrast` | `1` | 1 is unchanged |
| `--density` | `medium` | `light`, `medium`, `dark` |
| `--copies N` | `1` | Repeats the whole set |
| `--preview PNG` | | Saves a picture instead of printing |

`ruler` accepts `--density` and `--preview`.

## Labels

| Name | Print area, mm |
|---|---|
| `15 mm continuous` | any length x 11 (12 with an image) |
| `12 x 40` | 35 x 10 |
| `12.5 x 74 cable` | 68 x 10.5 |
| `14 x 22` | 18 x 11 |
| `14 x 30` | 26 x 11 |
| `14 x 40` | 35 x 11 |
| `14 x 50` | 45 x 11 |
| `15 x 30` | 26 x 11 |

## Scripts

The exit code is 0 on success, 1 if something went wrong (the message starts with `Error:`) and 2 for wrong options.
Warnings about QR codes that may not scan are shown, but the label is still printed. Use `--preview` to check first.

The **Shift** setting of the window also applies to `print`.

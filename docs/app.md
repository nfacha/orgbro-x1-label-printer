# Using the window

The preview at the bottom shows exactly what will be printed, dot for dot. The line below it shows the size in mm and
anything worth knowing about QR codes in the image.

## Text

| Control | What it does |
|---|---|
| Text box | One or more lines |
| Font, Bold, Italic | Any TrueType or OpenType font on your computer |
| Align | Aligns the lines, and places the content on labels with a fixed length |
| Size | Text size in mm. 0 makes the text as large as fits. |

## Images

**Add...** opens one or more files, **Paste** takes an image or copied files from the clipboard. Every image becomes its
own label. Click an image in the list to preview it. If there is text in the text box, it is printed next to every image,
so leave it empty for images only.

The settings below apply to all images.

| Control | What it does |
|---|---|
| Side of the text | Puts the image left or right of the text |
| Size on die-cut labels | `fit` keeps the whole image, `fill` cuts off the edges, `stretch` distorts it. Also used on tape with a set length. |
| Rotate | `auto` turns the image if it prints larger that way |
| Threshold | Higher prints more dots black |
| Brightness, Contrast | Adjust the image before it becomes black and white |
| Photo shading | Imitates greys with dots. Skipped for images that have almost no grey, so drawings stay sharp. |
| Invert | Swaps black and white |
| Crop margins | Cuts off white borders, so the content prints larger |
| Enlarge text beside QR codes | See below |

## QR codes

Codes are found automatically in your images. Each square of the code is redrawn with the same whole number of printer
dots, because uneven squares and shading make codes hard to scan.

| Message | Meaning |
|---|---|
| `code: 3 dots per square` | Good. More dots scan more easily. |
| `code: 2 dots per square` | The practical minimum. Hold the phone close. |
| `redrawn with fewer squares, same content` | The code was too detailed, so it was made again with less error correction. A logo in its middle is lost. |
| `probably not scan` | Too detailed for this label. The window asks before printing. |

The print head is only 96 dots wide, so shorter content gives larger squares: up to about 50 characters gets 3 dots, up
to about 150 gets 2. Use a short link for long addresses, and medium darkness, because heat makes the squares grow.

If a label image has text or a logo beside its code, that part is enlarged to the height of the tape and centred. Untick
**Enlarge text beside QR codes** to keep the original layout.

## Print

| Control | What it does |
|---|---|
| Label | The loaded label. The size names are width x length in mm. |
| Length | Continuous tape only. 0 makes the label as long as its content, up to 300 mm. |
| Darkness | light, medium or dark |
| Shift | Moves the print sideways, in dots of 1/8 mm, if it is off centre |
| Copies | Repeats the whole set |
| Check printer | Shows the status and battery. Prints nothing. |

Label, font, darkness and shift are remembered in `.x1print.json` in your home folder.

On tape, text prints 11 mm high and labels with an image use the full 12 mm of the print head. The rest of the 15 mm
width cannot be printed on.

## Problems

| Message or symptom | What to do |
|---|---|
| No X1 is paired | Pair the printer in the Bluetooth settings |
| Could not connect | Turn the printer on, close the phone app, and close other copies of this program |
| The printer did not answer | Turn the printer off and on |
| The printer did not confirm that it finished | Look at the paper before printing again. The label was sent and may have printed. |
| Pasting images on Linux needs wl-clipboard or xclip | Install the one for your desktop: `wl-clipboard` for Wayland, `xclip` for X11 |

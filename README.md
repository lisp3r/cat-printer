# cat-printer

Print images and text on the GT01 Bluetooth thermal printer (the cat-shaped one) from Linux.

## Install

`bluepy` is Linux only and compiles a small helper, so it needs a C compiler, `make` and the GLib headers (`glib2` on Arch, `libglib2.0-dev` on Debian and Ubuntu).

    $ python -m venv .venv
    $ .venv/bin/pip install -e .

The command is then `.venv/bin/cat-printer`, or just `cat-printer` after `source .venv/bin/activate`.

## Find the printer

Hold the button to turn the printer on. The green LED blinks until something connects to it. Look for `GT01`:

    $ bluetoothctl --timeout 10 scan on

Save its address, or pass it with `--mac` each time:

    $ export CAT_PRINTER_MAC=AA:BB:CC:DD:EE:FF

If it does not connect, make sure the phone app is closed.

## Print

    $ cat-printer image cat.jpg
    $ cat-printer image -t scan.png        # no dithering: scanned text, line art
    $ cat-printer text "First line" "Second line"
    $ cat-printer text -s 40 -a center "Big title"
    $ cat-printer text < note.txt
    $ cat-printer text -n "Log line"        # no blank paper at the end

Images are scaled to the paper width (384 dots) and long lines of text are wrapped. Without arguments `text` reads from the keyboard until Ctrl+D.

With `-n` the next print continues right after this one. The last lines stay inside the printer until more paper is fed, so print the final piece without `-n` to tear it off.

Add `-p preview.png` to see the result without printing and `-e 15000` to print darker (default is 12000). See `cat-printer image --help` and `cat-printer text --help` for everything else.

If some characters are printed as empty boxes, choose a font that has them with `-f font.ttf`.

## Connection

The first print connects to the printer and leaves a small background process that keeps the connection, so the next prints start faster. The printer stays connected until you turn it off with its button or run:

    $ cat-printer disconnect

This only closes the connection, it does not turn the printer off. If the connection is lost, the next print connects again. Ctrl+C stops the current print and disconnects.

## Tests

    $ python -m unittest

## Code

- `protocol.py` - printer commands and line encoding
- `image.py` - image to dots
- `text.py` - text to dots
- `ble.py` - Bluetooth connection
- `server.py` - background process that keeps the connection
- `client.py` - starts the background process and sends it print jobs
- `cli.py` - command line

## Examples

### Image, no didthering

```
$ cat-printer image ~/pics/rc9463aa4wj61.jpg --mac 'B7:26:A2:0D:CA:66'
```

![](./pics/photo_2027-01-01_22-01-25.jpg)


### Image, didthering

```
$ cat-printer image -t ~/pics/rc9463aa4wj61.jpg --mac 'B7:26:A2:0D:CA:66'
```

![](./pics/photo_2027-01-01_22-01-00.jpg)
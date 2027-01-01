import argparse
import os
import sys

from . import client
from .image import dither, load_image, preview, threshold
from .protocol import ENERGY, encode_job
from .text import FONT_SIZE, load_font, render_text


MAC_VARIABLE = 'CAT_PRINTER_MAC'


def parse_args(argv=None):
    printer = argparse.ArgumentParser(add_help=False)
    printer.add_argument('-m', '--mac', default=os.environ.get(MAC_VARIABLE),
                         help=f'printer address (default: ${MAC_VARIABLE})')

    common = argparse.ArgumentParser(add_help=False, parents=[printer])
    common.add_argument('-e', '--energy', type=int, default=ENERGY,
                        help='print darkness, 1-65535 (default: %(default)s)')
    common.add_argument('-p', '--preview', metavar='FILE',
                        help='save the result as an image instead of printing')

    parser = argparse.ArgumentParser(
        prog='cat-printer',
        description='Print images and text on the GT01 Bluetooth cat printer')
    commands = parser.add_subparsers(dest='command', required=True)

    image = commands.add_parser('image', parents=[common], help='print an image')
    image.add_argument('file')
    image.add_argument('-t', '--threshold', action='store_true',
                       help='no dithering, good for scanned text and line art')

    text = commands.add_parser('text', parents=[common], help='print text')
    text.add_argument('lines', nargs='*', metavar='LINE',
                      help='lines to print, read from stdin if omitted')
    text.add_argument('-s', '--size', type=int, default=FONT_SIZE,
                      help='font size in dots (default: %(default)s)')
    text.add_argument('-f', '--font', help='path to a .ttf or .otf font')
    text.add_argument('-a', '--align', choices=('left', 'center', 'right'),
                      default='left')
    text.add_argument('-n', '--no-margin', action='store_true',
                      help='do not feed blank paper at the end, so that the '
                           'next print continues right after this one')

    commands.add_parser('disconnect', parents=[printer],
                        help='disconnect from the printer, which otherwise '
                             'stays connected after printing')

    args = parser.parse_args(argv)
    if not args.mac and not getattr(args, 'preview', None):
        parser.error(f'set the printer address with --mac or ${MAC_VARIABLE}')
    if args.command == 'text' and args.size < 1:
        parser.error('size must be positive')
    return args


def image_rows(args) -> tuple:
    """Returns rows of dots and whether to use the text print mode."""
    img = load_image(args.file)
    return (threshold(img) if args.threshold else dither(img)), args.threshold


def text_rows(args) -> tuple:
    if args.lines:
        text = ''.join(line + '\n' for line in args.lines)
    else:
        if sys.stdin.isatty():
            print('Enter text, then press Ctrl+D on an empty line to print:',
                  file=sys.stderr)
        text = sys.stdin.read()
    return render_text(text, load_font(args.font, args.size), args.align), True


def make_job(args):
    """Returns the data to print, or None if only a preview is needed."""
    rows, text_mode = (image_rows if args.command == 'image' else text_rows)(args)
    margin = not getattr(args, 'no_margin', False)
    job = encode_job(rows, text_mode, args.energy, margin)
    if args.preview:
        preview(rows).save(args.preview)
        return None
    return job


def main(argv=None):
    args = parse_args(argv)
    try:
        if args.command == 'disconnect':
            if not client.disconnect(args.mac):
                print('The printer is not connected')
            return
        job = make_job(args)
        if job:
            client.send(args.mac, job)
    except (OSError, ValueError) as err:
        sys.exit(f'cat-printer: {err}')
    except client.PrinterError as err:
        sys.exit(f'cat-printer: cannot print: {err}')
    except KeyboardInterrupt:
        sys.exit(130)

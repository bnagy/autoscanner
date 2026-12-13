"""Write the inferred shape as text, one block per line shape, with colour where a line departs.

The inference is `autoscanner.infer`; this is the text rendering of what it returns. The report
prints the pattern with a bar at each customary caesura, the loss, the candidates that were tried,
and a row per position with what the lines put there.

    /Users/ben/venv/py314/bin/python spike/infer_meter.py --out artefacts/epodes-inferred.txt

`--plain` prints the same table without colour, for a file that is read rather than looked at.
"""

from __future__ import annotations

import argparse
from pathlib import Path

import scan_aeneid as sa
from matplotlib import colormaps

from autoscanner import infer
from autoscanner.model import Line

#: How wide one painted cell is.
CELL = 5


def _paint(text: str, colour: str) -> str:
    """Return *text* painted with an ANSI colour.

    Args:
        text: What to paint.
        colour: The escape that starts the colour.

    Returns:
        The painted text, reset afterwards.
    """
    return f'{colour}{text}\x1b[0m'


def _swatch(share: float) -> str:
    """Return the escape that paints a cell for a share of lines.

    A position every line matches is black; the others take the viridis colour of their share, with
    the text set black on the bright end and white on the dark one so that it stays readable.

    Args:
        share: The share of lines the position accounts for.

    Returns:
        The escape that starts the cell's painting.
    """
    if share >= 1:
        return '\x1b[1m\x1b[30m'
    red, green, blue, _ = colormaps['viridis'](share)
    red, green, blue = int(red * 255), int(green * 255), int(blue * 255)
    ink = 30 if share > 0.6 else 97
    return f'\x1b[{ink}m\x1b[48;2;{red};{green};{blue}m'


def block(label: str, shape: infer.Shape, plain: bool) -> list[str]:
    """Return one shape's block.

    Args:
        label: What the shape is called, such as `odd lines`.
        shape: The shape the inference returned.
        plain: Whether to print without colour.

    Returns:
        The block's lines, without a trailing blank.
    """
    customary = shape.customary()
    marked = ''
    for index, symbol in enumerate(shape.pattern, start=1):
        marked += f'{symbol} | ' if index in customary else f'{symbol} '
    total = shape.positions * shape.lines
    out = [
        f'{label}   lines {shape.lines}   positions {shape.positions}',
        f'  pattern  {marked.strip()}',
        f'  loss     {shape.loss} of {total} positions, {1 - shape.loss / total:.2%} accounted for',
    ]
    tried = ', '.join(
        f'{count}: {"no fit" if cost is None else cost}'
        for count, cost in sorted(shape.trials.items(), reverse=True)
    )
    out.append(f'  tried    {tried}')
    breaks = shape.caesurae()
    out.append(
        '  caesura  '
        + ' '.join(
            f'{breaks[index] * 100:>3.0f}{"|" if index in customary else " "}' for index in breaks
        )
    )
    shares = shape.shares()
    if plain:
        out.append(
            '  pos      ' + ' '.join(f'{index:>3}' for index in range(1, shape.positions + 1))
        )
        out.append('  symbol   ' + ' '.join(f'{symbol:>3}' for symbol in shape.pattern))
        out.append('  share    ' + ' '.join(f'{share * 100:>3.0f}' for share in shares))
    else:
        out.append(
            '  symbol   '
            + ' '.join(
                _paint(f'{symbol:^{CELL}}', _swatch(share))
                for symbol, share in zip(shape.pattern, shares, strict=True)
            )
        )
        out.append(
            '  share    '
            + ' '.join(_paint(f'{share * 100:^{CELL}.0f}', _swatch(share)) for share in shares)
        )
    out.append('  position heavy light  pair  symbol')
    for index, symbol in enumerate(shape.pattern, start=1):
        realised = shape.realisations(index)
        out.append(
            f'  {index:>8} {realised[("S",)]:>5} {realised[("w",)]:>5} '
            f'{realised[("w", "w")]:>5}  {symbol:>6}'
        )
    return out



def render(lines: list[Line], work: str, meter: str, plain: bool) -> str:
    """Return the whole report.

    Args:
        lines: The work's lines, in artefact order.
        work: The work's name.
        meter: The label the lines carry.
        plain: Whether to print without colour.

    Returns:
        The report's text.
    """
    out = [f'{work}   {meter}   lines {len(lines)}   positions inferred from the weights', '']
    for group, label in ((lines[0::2], 'odd lines'), (lines[1::2], 'even lines')):
        shape = infer.study(group)
        if shape is None:
            out.append(f'{label}: no pattern fits {len(group)} lines')
        else:
            out.extend(block(label, shape, plain))
        out.append('')
    return '\n'.join(out)


def main(argv: list[str] | None = None) -> int:
    """Infer the shapes of a work's lines and write the report.

    Args:
        argv: The command line, or None to read ``sys.argv``.

    Returns:
        The process exit status.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--artefact', type=Path, default=Path('artefacts/gold'))
    parser.add_argument('--author', default='Horace')
    parser.add_argument('--work', default='Epodes')
    parser.add_argument('--meter', default='iambic_strophe')
    parser.add_argument('--out', type=Path, default=Path('artefacts/epodes-inferred.txt'))
    parser.add_argument('--plain', action='store_true', help='print without colour')
    args = parser.parse_args(argv)

    read = [
        line
        for _, line in sa.read_lines(args.artefact, 0, None, args.author, args.work)
        if line.meter == args.meter
    ]
    text = render(read, args.work, args.meter, args.plain)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(text, encoding='utf-8')
    print(text)
    print(f'report: {args.out}')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())


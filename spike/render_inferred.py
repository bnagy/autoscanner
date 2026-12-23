"""Draw the inferred shape, one panel per line shape, coloured by how the lines fill it.

The inference is `autoscanner.infer`; this is the figure. Every weight cell shares one ramp: its
dark end is a position every line fills as it stands, and its bright end is the panel's most
variable position. A customary caesura is a cell of its own, grey by how often the lines break
there.

    /Users/ben/venv/py314/bin/python spike/render_inferred.py

The figure is `artefacts/epodes-inferred.png`.
"""

from __future__ import annotations

import argparse
import json
from collections.abc import Sequence
from pathlib import Path

import matplotlib

matplotlib.use('Agg')

import numpy
import scan_common as sa
from matplotlib import colormaps, font_manager
from matplotlib.cm import ScalarMappable
from matplotlib.colors import ListedColormap, Normalize
from matplotlib.figure import Figure
from matplotlib.patches import Rectangle

from autoscanner import infer
from autoscanner.infer import Shape

#: Where Roboto Condensed lives when it is installed, which is not a project dependency.
FONTS = (
    Path.home() / 'Library' / 'Fonts' / 'RobotoCondensed-VariableFont_wght.ttf',
    Path('/Library/Fonts/RobotoCondensed-VariableFont_wght.ttf'),
)

#: How bright a cell must be before its text is written black.
DARK = 0.6

#: Where the ramp starts, so that its dark end is a colour rather than black.
LOW = 0.2

#: Inferno cut off before its black end, which is the ramp the cells and the bar share.
RAMP = ListedColormap(colormaps['inferno'](numpy.linspace(LOW, 1, 256)))

#: Watson's pattern for the two lines of the strophe, with his pipes for the caesura preferences.
WATSON: dict[str, str] = {
    'odd lines': 'x R w R x | R w | S x S w S',
    'even lines': 'x R w S x S w S',
}


def _family() -> str:
    """Register Roboto Condensed if it is installed and return the family to draw with.

    Returns:
        The family name, or the one matplotlib already had when the font is not installed.
    """
    for candidate in FONTS:
        if candidate.exists():
            font_manager.fontManager.addfont(str(candidate))
            return str(font_manager.FontProperties(fname=str(candidate)).get_name())
    return str(matplotlib.rcParams['font.family'][0])


matplotlib.rcParams['font.family'] = _family()


def _face(symbol: str, spread: float, frequency: float = 0.0) -> tuple[
    tuple[float, float, float], str
]:
    """Return the face colour of a cell and the colour its text is written in.

    Every weight sits on one ramp, whose dark end is a dark purple rather than black and whose
    bright end is the panel's most variable position: a fixed weight sits at the dark end because
    every line takes it the same way, and an anceps or an R is placed by how far the lines vary from
    taking it one way. A caesura's own cell is grey by how often the lines break there, so that a
    break in 85% of the lines is grey 0.15.

    Args:
        symbol: The symbol the cell carries.
        spread: The share of lines in which the position is not a single heavy syllable.
        frequency: For a caesura, the share of lines that break where it stands.

    Returns:
        The face colour, and the text colour that reads on it.
    """
    if symbol == '|':
        grey = max(0.0, min(1.0, 1 - frequency))
        face = (grey, grey, grey)
    else:
        face = tuple(RAMP(min(spread, 1.0))[:3])
    bright = 0.299 * face[0] + 0.587 * face[1] + 0.114 * face[2]
    return face, ('black' if bright > DARK else 'white')


def _panel(
    figure: Figure,
    left: float,
    bottom: float,
    width: float,
    height: float,
    label: str,
    shape: Shape,
    watson: str | None = None,
) -> None:
    """Draw one shape's pattern row, with Watson's pattern of the same line beneath it.

    The row is one cell per position, and a customary caesura is a cell of its own between them, so
    the pipe sits in a box like every other symbol.

    Args:
        figure: The figure to draw on.
        left: Where the row starts across the figure.
        bottom: Where the row starts up the figure.
        width: How wide the row is.
        height: How tall the panel is.
        label: What the shape is called, such as `odd lines`.
        shape: What the inference returned.
        watson: The handbook pattern to print beneath, or None to print none.
    """
    customary = shape.customary()
    breaks = shape.caesurae()
    heavy = {index: shape.heavy_share(index) for index in range(1, shape.positions + 1)}
    cells: list[tuple[str, int | None]] = []
    labels: list[str] = []
    for index, symbol in enumerate(shape.pattern, start=1):
        cells.append((symbol, index))
        labels.append(str(index))
        if index in customary:
            cells.append(('|', index))
            labels.append('')
    axes = figure.add_axes((left, bottom, width, height))
    axes.set_xlim(0, len(cells))
    axes.set_ylim(0, 3)
    axes.invert_yaxis()
    axes.axis('off')
    axes.text(-0.15, 1.5, 'pattern', ha='right', va='center', fontsize=11)
    for number, (symbol, index) in enumerate(cells):
        if symbol == '|':
            face, ink = _face(symbol, 0.0, breaks[index] if index is not None else 0.0)
        else:
            face, ink = _face(symbol, 1 - heavy[index] if index is not None else 0.0)
        axes.add_patch(
            Rectangle((number, 1), 1, 1, facecolor=face, edgecolor='white', linewidth=1)
        )
        axes.text(
            number + 0.5,
            1.5,
            symbol,
            ha='center',
            va='center',
            color=ink,
            fontsize=16,
            fontweight='bold',
        )
    for number, place in enumerate(labels):
        if place:
            axes.text(number + 0.5, 0.8, place, ha='center', va='bottom', fontsize=9)
    if watson is not None:
        axes.text(0, 2.5, f'Watson   {watson}', ha='left', va='center', fontsize=11)
    axes.text(
        0,
        0.2,
        f'{label}   lines {shape.lines}   positions {shape.positions}   loss {shape.loss} of '
        f'{shape.positions * shape.lines} ({1 - shape.loss / (shape.positions * shape.lines):.2%}'
        ' accounted for)',
        ha='left',
        va='top',
        fontsize=12,
        fontweight='bold',
    )



def draw(path: Path, lines: Sequence) -> None:
    """Draw both shapes and save the figure.

    Args:
        path: Where the figure is written.
        lines: The work's lines, in artefact order.
    """
    figure = Figure(figsize=(15, 5.4), dpi=150)
    figure.suptitle(
        'Horace, Epodes: the pattern inferred from gold weights', fontsize=14, y=0.985
    )
    shapes = ((lines[0::2], 'odd lines'), (lines[1::2], 'even lines'))
    for row, (group, label) in enumerate(shapes):
        shape = infer.study(group)
        if shape is None:
            continue
        _panel(figure, 0.13, 0.6 - row * 0.42, 0.8, 0.34, label, shape, WATSON[label])
    bar = figure.add_axes((0.13, 0.09, 0.4, 0.018))
    figure.colorbar(ScalarMappable(norm=Normalize(0, 1), cmap=RAMP), cax=bar,
                    orientation='horizontal')
    path.parent.mkdir(parents=True, exist_ok=True)
    figure.savefig(path, facecolor='white')
    print(f'figure: {path}')


def draw_one(path: Path, title: str, lines: Sequence, label: str) -> None:
    """Draw one inferred shape and save the figure.

    Args:
        path: Where the figure is written.
        title: The title across the top of the figure.
        lines: The lines the shape is inferred from.
        label: What the shape is called, such as `hendecasyllables`.
    """
    figure = Figure(figsize=(15, 3.4), dpi=150)
    figure.suptitle(title, fontsize=14, y=0.97)
    shape = infer.study(lines)
    if shape is None:
        print(f'no shape from {len(lines)} lines')
        return
    _panel(figure, 0.13, 0.28, 0.8, 0.5, label, shape)
    bar = figure.add_axes((0.13, 0.10, 0.4, 0.018))
    figure.colorbar(ScalarMappable(norm=Normalize(0, 1), cmap=RAMP), cax=bar,
                    orientation='horizontal')
    path.parent.mkdir(parents=True, exist_ok=True)
    figure.savefig(path, facecolor='white')
    print(f'figure: {path}')


def scan_shape(path: Path, positions: int) -> Shape | None:
    """Return the shape inferred from the weights our own scans chose.

    Args:
        path: The scan JSONL file a driver wrote.
        positions: How many weights a line must carry to be used.

    Returns:
        The inferred shape, or None when no line carries that many weights.
    """
    weights: list[tuple[str, ...]] = []
    for raw in path.read_text(encoding='utf-8').splitlines():
        if not raw.strip():
            continue
        record = json.loads(raw)
        marks = str(record.get('marks', '')).replace('.', '').replace('|', '')
        if len(marks) == positions:
            weights.append(tuple('S' if mark == 'S' else 'w' for mark in marks))
    result = infer.infer(weights, positions)
    if result is None:
        return None
    pattern, groupings, loss = result
    return Shape(
        positions=positions,
        pattern=pattern,
        groupings=groupings,
        ends=tuple(() for _ in groupings),
        loss=loss,
        trials={positions: loss},
    )


def draw_compare(
    path: Path, title: str, lines: Sequence, scan_path: Path, positions: int
) -> None:
    """Draw the gold-inferred shape above the shape inferred from our own scans.

    Args:
        path: Where the figure is written.
        title: The title across the top of the figure.
        lines: The lines the gold shape is inferred from.
        scan_path: The scan records the second shape is inferred from.
        positions: How many weights each line fills.
    """
    figure = Figure(figsize=(15, 5.8), dpi=150)
    figure.suptitle(title, fontsize=14, y=0.975)
    gold = infer.study(lines)
    if gold is not None:
        _panel(figure, 0.13, 0.58, 0.8, 0.3, 'gold weights', gold)
    ours = scan_shape(scan_path, positions)
    if ours is not None:
        _panel(figure, 0.13, 0.16, 0.8, 0.3, 'our scans', ours)
    bar = figure.add_axes((0.13, 0.06, 0.4, 0.018))
    figure.colorbar(ScalarMappable(norm=Normalize(0, 1), cmap=RAMP), cax=bar,
                    orientation='horizontal')
    path.parent.mkdir(parents=True, exist_ok=True)
    figure.savefig(path, facecolor='white')
    print(f'figure: {path}')


def main(argv: list[str] | None = None) -> int:
    """Draw the figure.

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
    parser.add_argument(
        '--weights', type=int, default=0, help='keep only lines with this many weights'
    )
    parser.add_argument('--one', action='store_true', help='draw one panel from every line read')
    parser.add_argument(
        '--scan', type=Path, default=None, help='a scan file to infer our weights from'
    )
    parser.add_argument('--out', type=Path, default=Path('artefacts/epodes-inferred.png'))
    args = parser.parse_args(argv)
    read = [
        line
        for _, line in sa.read_lines(args.artefact, 0, None, args.author, args.work)
        if line.meter == args.meter
    ]
    if args.weights:
        read = [line for line in read if len(infer.weights_of(line) or ()) == args.weights]
    if args.one:
        if args.scan is not None:
            draw_compare(
                args.out,
                f'{args.author}, {args.work}: inferred from gold and from our scans',
                read,
                args.scan,
                args.weights or 11,
            )
        else:
            draw_one(
                args.out,
                f'{args.author}, {args.work}: the pattern inferred from gold weights',
                read,
                args.meter,
            )
    else:
        draw(args.out, read)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())


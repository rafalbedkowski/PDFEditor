import sys
from pathlib import Path

import pymupdf as pdf


def create_assets(destination):
    svg = b"""<svg xmlns="http://www.w3.org/2000/svg" width="100" height="100" viewBox="0 0 100 100">
      <rect x="7" y="7" width="86" height="86" rx="21" fill="#4636D8"/>
      <path d="M34 24 H55 L67 37 V75 H34 Z M55 24 V37 H67 M42 49 H58 M42 59 H58"
        fill="none" stroke="#fff" stroke-width="4" stroke-linejoin="round" stroke-linecap="round"/>
    </svg>"""
    with pdf.open(stream=svg, filetype="svg") as document:
        for name, size in (("Icon", 44), ("Tile", 150), ("StoreLogo", 50)):
            scale = size / 100
            document[0].get_pixmap(matrix=pdf.Matrix(scale, scale), alpha=True).save(
                destination / f"{name}.png"
            )


if __name__ == "__main__":
    create_assets(Path(sys.argv[1]))

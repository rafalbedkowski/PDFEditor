import os
import re
import statistics
import sys
from dataclasses import dataclass
from functools import cached_property
from io import BytesIO
from pathlib import Path

import pymupdf as pdf
from fontTools.ttLib import TTFont, TTLibError
from fontTools.ttLib.tables._c_m_a_p import CmapSubtable

from localization import EditorError
from pdf_objects import graphics_on, move_graphics, parse_page

pdf.TOOLS.set_small_glyph_heights(True)

PDF_FONTS = {
    "helvetica": "helv",
    "helveticabold": "hebo",
    "helveticaoblique": "heit",
    "helveticaboldoblique": "hebi",
    "timesroman": "tiro",
    "timesbold": "tibo",
    "timesitalic": "tiit",
    "timesbolditalic": "tibi",
    "courier": "cour",
    "courierbold": "cobo",
    "courieroblique": "coit",
    "courierboldoblique": "cobi",
}
FONT_ASSETS = Path(__file__).resolve().parent / "assets" / "fonts"


def font_directories():
    if sys.platform == "win32":
        windows = Path(os.environ.get("WINDIR", "C:/Windows"))
        user = Path(os.environ.get("LOCALAPPDATA", Path.home()))
        return (windows / "Fonts", user / "Microsoft/Windows/Fonts")
    if sys.platform == "darwin":
        return (
            Path("/System/Library/Fonts"),
            Path("/Library/Fonts"),
            Path.home() / "Library/Fonts",
        )
    data = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local/share"))
    return (
        Path("/usr/share/fonts"),
        Path("/usr/local/share/fonts"),
        data / "fonts",
        Path.home() / ".fonts",
    )


@dataclass(frozen=True)
class Fragment:
    text: str
    bounds: pdf.Rect
    origin: pdf.Point
    family: str
    size: float
    color: tuple[float, float, float]
    opacity: float
    bold: bool
    italic: bool
    editable: bool

    @property
    def numeric(self):
        return bool(
            re.fullmatch(
                r"[($€£¥₹+−-]*\s*\d[\d\s.,\u2019']*\s*(?:[$€£¥₹%)]|[A-Z]{3})?",
                self.text.strip(),
            )
        )


@dataclass(frozen=True)
class Placement:
    face: "Typeface"
    origin: pdf.Point
    bounds: pdf.Rect


@dataclass
class Typeface:
    font: pdf.Font
    label: str
    buffer: bytes | None = None
    builtin: str | None = None

    def covers(self, value):
        if self.builtin and any(
            ord(char) > 255 or 127 <= ord(char) < 160 for char in value
        ):
            return False
        return all(self.font.has_glyph(ord(char), fallback=False) for char in value)

    @cached_property
    def names(self):
        names = {font_key(self.font.name)}
        if self.buffer:
            try:
                with TTFont(BytesIO(self.buffer), lazy=True) as font:
                    table = font["name"]
                    names.update(
                        font_key(name)
                        for identifier in (4, 6)
                        if (name := table.getDebugName(identifier))
                    )
            except (OSError, KeyError, TTLibError, ValueError):
                pass
        return names


def font_key(name):
    name = re.sub(r"^[A-Z]{6}\+", "", name)
    return re.sub(r"[^a-z0-9]", "", name.lower())


class Fonts:
    def __init__(self, document):
        self.document = document
        self.embedded = {}

    def restore_subset_cmap(self, xref, buffer):
        # Some simple PDF fonts embed a byte-indexed TrueType subset and
        # keep the Unicode mapping exclusively in the PDF's ToUnicode stream.
        kind, reference = self.document.xref_get_key(xref, "ToUnicode")
        if kind != "xref" or self.document.xref_get_key(xref, "Encoding")[0] != "null":
            return buffer
        with TTFont(BytesIO(buffer)) as font:
            if font.getBestCmap():
                return buffer
            byte_cmap = font["cmap"].getcmap(1, 0)
            if byte_cmap is None:
                return buffer
            stream = self.document.xref_stream(int(reference.split()[0]))
            if not stream:
                return buffer
            mapping = {}
            for block in re.findall(rb"beginbfchar\b(.*?)endbfchar\b", stream, re.S):
                for code, text in re.findall(
                    rb"<([\da-fA-F]{2})>\s*<([\da-fA-F]{4})>", block
                ):
                    point = int(text, 16)
                    glyph = byte_cmap.cmap.get(int(code, 16))
                    if (
                        point
                        and not 0xD800 <= point <= 0xDFFF
                        and glyph
                        and glyph != ".notdef"
                    ):
                        mapping[point] = glyph
            if not mapping:
                return buffer
            cmap = CmapSubtable.newSubtable(4)
            cmap.platformID, cmap.platEncID, cmap.language = 3, 1, 0
            cmap.cmap = mapping
            font["cmap"].tables.append(cmap)
            output = BytesIO()
            font.save(output)
            return output.getvalue()

    @cached_property
    def installed(self):
        index = {}
        for directory in font_directories():
            for path in sorted(directory.rglob("*")):
                if path.suffix.lower() not in {".ttf", ".otf", ".ttc", ".otc"}:
                    continue
                # The collection header stores the number of embedded font faces.
                count = 1
                try:
                    with path.open("rb") as source:
                        header = source.read(12)
                    collection = header.startswith(b"ttcf")
                    if collection:
                        count = int.from_bytes(header[8:12], "big")
                    for face in range(count):
                        with TTFont(
                            path, fontNumber=face if collection else -1, lazy=True
                        ) as font:
                            for identifier in (4, 6):
                                name = font["name"].getDebugName(identifier)
                                if name:
                                    index.setdefault(
                                        font_key(name),
                                        (path, face if collection else None),
                                    )
                except (OSError, KeyError, TTLibError, ValueError, IndexError):
                    continue
        return index

    def match(self, page, fragment, value, scanned):
        key = font_key(fragment.family)
        if not scanned:
            original = None
            for xref, _, subtype, base, *_ in page.get_fonts(full=True):
                if xref not in self.embedded:
                    self.embedded[xref] = None
                    try:
                        _, _, _, buffer = self.document.extract_font(xref)
                        if buffer:
                            if subtype == "TrueType":
                                try:
                                    buffer = self.restore_subset_cmap(xref, buffer)
                                except (TTLibError, KeyError, ValueError, RuntimeError):
                                    pass
                            self.embedded[xref] = Typeface(
                                pdf.Font(fontbuffer=buffer), "Font osadzony", buffer
                            )
                    except (ValueError, RuntimeError):
                        pass
                candidate = self.embedded[xref]
                if candidate and (key == font_key(base) or key in candidate.names):
                    if candidate.covers(value):
                        return candidate
                    if original is None:
                        original = candidate
            builtin = PDF_FONTS.get(key)
            if builtin:
                candidate = Typeface(
                    pdf.Font(fontname=builtin), "Oryginalny font PDF", builtin=builtin
                )
                if candidate.covers(value):
                    return candidate
                original = original or candidate
            for location, label in (
                (self.bundled.get(key), "Dopasowany font dołączony"),
                (self.installed.get(key), "Dopasowany font systemowy"),
            ):
                candidate = self.load_typeface(location, label)
                if candidate and candidate.covers(value):
                    return candidate
            if original:
                missing = ", ".join(
                    repr(char)
                    for char in dict.fromkeys(value)
                    if not original.covers(char)
                )
                raise EditorError(
                    "Czcionka {family} nie zawiera znaków: {missing}. "
                    "Zainstaluj pełną wersję tego kroju lub zmień treść.",
                    family=fragment.family,
                    missing=missing,
                )
            raise EditorError(
                "Zainstaluj czcionkę {family}, aby edytować ten fragment w oryginalnym kroju.",
                family=fragment.family,
            )

        serif = any(part in key for part in ("times", "serif", "roman", "georgia"))
        mono = any(part in key for part in ("courier", "mono", "consolas"))
        windows = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts"
        suffix = (
            "bi"
            if fragment.bold and fragment.italic
            else "bd"
            if fragment.bold
            else "i"
            if fragment.italic
            else ""
        )
        fallback = ("cour" if mono else "times" if serif else "arial") + suffix
        family = "Courier New" if mono else "Times New Roman" if serif else "Arial"
        variant = (
            " Bold Italic"
            if fragment.bold and fragment.italic
            else (" Bold" if fragment.bold else " Italic" if fragment.italic else "")
        )
        portable = (
            "Liberation Mono"
            if mono
            else "Liberation Serif"
            if serif
            else "Liberation Sans"
        ) + variant
        substitute = self.installed.get(
            font_key(family + variant)
        ) or self.installed.get(font_key(portable))
        if substitute is None and sys.platform == "win32":
            substitute = (windows / (fallback + ".ttf"), None)
        candidate = self.load_typeface(substitute, "Zamiennik systemowy")
        if candidate and candidate.covers(value):
            return candidate

        style = 2 * fragment.bold + fragment.italic
        names = (
            ("cour", "coit", "cobo", "cobi")
            if mono
            else ("tiro", "tiit", "tibo", "tibi")
            if serif
            else ("helv", "heit", "hebo", "hebi")
        )
        candidate = Typeface(
            pdf.Font(fontname=names[style]), "Zamiennik PDF", builtin=names[style]
        )
        if candidate.covers(value):
            return candidate
        buffer = candidate.font.buffer
        if buffer:
            candidate = Typeface(pdf.Font(fontbuffer=buffer), "Zamiennik PDF", buffer)
            if candidate.covers(value):
                return candidate
        raise EditorError(
            "Brak dostępnej czcionki zawierającej wszystkie wpisane znaki."
        )

    @staticmethod
    def load_typeface(location, label):
        if location is None:
            return None
        path, face = location
        try:
            if face is None:
                buffer = path.read_bytes()
            else:
                data = BytesIO()
                with TTFont(path, fontNumber=face) as font:
                    font.save(data)
                buffer = data.getvalue()
            return Typeface(pdf.Font(fontbuffer=buffer), label, buffer)
        except (OSError, ValueError, RuntimeError, TTLibError):
            return None

    @cached_property
    def bundled(self):
        return {font_key(path.stem): (path, None) for path in FONT_ASSETS.glob("*.ttf")}


class Editor:
    def __init__(self, path):
        self.source = Path(path).read_bytes()
        self.document = pdf.open(stream=self.source, filetype="pdf")
        if self.document.needs_pass or not len(self.document):
            self.document.close()
            raise EditorError(
                "Dokument jest zabezpieczony hasłem lub nie zawiera stron."
            )
        if self.document.get_sigflags() > 0:
            self.document.close()
            raise EditorError(
                "Dokument zawiera pole podpisu. Edycja mogłaby unieważnić podpis."
            )
        self.fonts = Fonts(self.document)
        self.pages = {}
        self.scans = set()
        self.edits = {}
        self.offsets = {}
        self.graphics = {}
        self.graphic_offsets = {}

    @property
    def changed(self):
        return self.edits.keys() | self.offsets.keys()

    def value(self, number, index):
        return self.edits.get((number, index), self.pages[number][index].text)

    def page_graphics(self, number):
        if number not in self.graphics:
            page = self.document[number]
            self.graphics[number] = graphics_on(page, parse_page(page))
        return self.graphics[number]

    def graphic_bounds(self, number, index):
        box = self.page_graphics(number)[index].hitbox
        dx, dy = self.graphic_offsets.get((number, index), (0, 0))
        return box + (dx, dy, dx, dy)

    def needs_ocr(self, number):
        page = self.document[number]
        if any(
            span["type"] != 3
            and span["opacity"] > 0
            and any(
                chr(char[0]).isalnum()
                for char in span["chars"]
                if 0 <= char[0] <= 0x10FFFF
            )
            for span in page.get_texttrace()
        ):
            return False
        bounds = page.rect * page.derotation_matrix
        return any(
            (pdf.Rect(image["bbox"]) & bounds).get_area() >= bounds.get_area() * 0.4
            for image in page.get_image_info()
        )

    def fragments(self, number, tessdata):
        if number in self.pages:
            return self.pages[number]
        page = self.document[number]
        scanned = self.needs_ocr(number)
        if scanned:
            self.scans.add(number)
            if not all(
                (tessdata / (lang + ".traineddata")).is_file()
                for lang in ("pol", "eng")
            ):
                raise EditorError(
                    "Brakuje modeli OCR. Uruchom setup.ps1, aby pobrać język polski i angielski."
                )
            if page.rotation:
                raise EditorError(
                    "Edycja skanu wymaga strony bez obrotu zapisanego w PDF."
                )
            textpage = page.get_textpage_ocr(
                language="pol+eng", dpi=250, full=True, tessdata=str(tessdata)
            )
        else:
            textpage = None
        data = page.get_text(
            "dict",
            flags=pdf.TEXTFLAGS_DICT & ~pdf.TEXT_PRESERVE_IMAGES,
            textpage=textpage,
        )
        fragments = []
        for block in data["blocks"]:
            for line in block.get("lines", ()):
                spans = line["spans"]
                if scanned and spans:
                    spans = [
                        dict(
                            spans[0],
                            text="".join(span["text"] for span in spans),
                            bbox=line["bbox"],
                            size=statistics.median(span["size"] for span in spans),
                        )
                    ]
                for span in spans:
                    if not span["text"].strip() or (
                        not scanned and span.get("alpha", 255) == 0
                    ):
                        continue
                    fragments.append(
                        Fragment(
                            span["text"],
                            pdf.Rect(span["bbox"]),
                            pdf.Point(span["origin"]),
                            span["font"],
                            span["size"],
                            pdf.sRGB_to_pdf(span["color"]),
                            span.get("alpha", 255) / 255,
                            bool(span["flags"] & pdf.TEXT_FONT_BOLD),
                            bool(span["flags"] & pdf.TEXT_FONT_ITALIC),
                            line["wmode"] == 0 and tuple(line["dir"]) == (1.0, 0.0),
                        )
                    )
        self.pages[number] = fragments
        return fragments

    def placement(self, number, index, value):
        fragment = self.pages[number][index]
        if not fragment.editable:
            raise EditorError("Ten fragment ma nietypowy kierunek pisma.")
        if any(ord(char) < 32 or ord(char) == 127 for char in value):
            raise EditorError("Wpisz tekst w jednym wierszu, bez znaków sterujących.")
        scanned = number in self.scans
        if not value.strip():
            return None
        face = self.fonts.match(self.document[number], fragment, value, scanned)
        width = face.font.text_length(value, fontsize=fragment.size)
        dx, dy = self.offsets.get((number, index), (0, 0))
        x = (
            fragment.bounds.x1 - width
            if fragment.numeric and not scanned
            else fragment.origin.x
        )
        origin = pdf.Point(x + dx, fragment.origin.y + dy)
        bounds = pdf.Rect(
            origin.x, fragment.bounds.y0 + dy, origin.x + width, fragment.bounds.y1 + dy
        )
        page = self.document[number]
        limits = (page.rect * page.derotation_matrix) + (-0.25, -0.25, 0.25, 0.25)
        if not limits.contains(bounds) or (
            scanned and not (dx or dy) and bounds.x1 > fragment.bounds.x1 + 0.25
        ):
            raise EditorError(
                "Tekst nie mieści się w tym miejscu przy zachowaniu rozmiaru czcionki."
            )
        return Placement(face, origin, bounds)

    def display_bounds(self, number):
        bounds = {}
        for index, fragment in enumerate(self.pages.get(number, ())):
            key = number, index
            placement = (
                self.placement(number, index, self.value(number, index))
                if (key in self.edits or key in self.offsets)
                else None
            )
            bounds[index] = placement.bounds if placement else fragment.bounds
        return bounds

    def render(self, target, number):
        indices = sorted(index for page, index in self.changed if page == number)
        moved = {
            index: offset
            for (page, index), offset in self.graphic_offsets.items()
            if page == number
        }
        page = target[number]
        if moved:
            if indices and number in self.scans:
                raise EditorError(
                    "Na stronie skanu przesuń obraz albo edytuj rozpoznany tekst."
                )
            move_graphics(page, self.page_graphics(number), moved)
        if not indices:
            return
        if any(page.annots(types=(pdf.PDF_ANNOT_REDACT,))):
            raise EditorError(
                "Strona zawiera oczekujące redakcje PDF. Usuń je przed edycją tekstu."
            )
        scanned = number in self.scans
        placements = {
            index: self.placement(number, index, self.value(number, index))
            for index in indices
        }
        fragments = self.pages[number]
        for index, placement in placements.items():
            if placement is None:
                continue
            original = fragments[index].bounds
            for other_index, other in enumerate(fragments):
                if other_index == index:
                    continue
                other_position = placements.get(other_index)
                if other_index in placements and other_position is None:
                    continue
                other_box = other_position.bounds if other_position else other.bounds
                overlap = (placement.bounds & other_box).get_area()
                old_overlap = (original & other.bounds).get_area()
                if (
                    overlap
                    > old_overlap
                    + min(placement.bounds.height, other_box.height) * 0.35
                ):
                    raise EditorError(
                        "Brakuje miejsca. Tekst nachodziłby na inny fragment strony."
                    )
        for index in indices:
            fragment = self.pages[number][index]
            rect = fragment.bounds
            if scanned:
                area = rect
                fill = scan_background(page, area)
            else:
                center = (rect.y0 + rect.y1) / 2
                area = pdf.Rect(
                    rect.x0 + 0.02, center - 0.05, rect.x1 - 0.02, center + 0.05
                )
                fill = False
            for other in self.pages[number]:
                if other is not fragment and (other.bounds & area).get_area() > 0.1:
                    raise EditorError(
                        "Pola tekstowe nachodzą na siebie. Wybierz fragment o osobnym polu."
                    )
            page.add_redact_annot(area, fill=fill, cross_out=False)
        page.apply_redactions(
            images=pdf.PDF_REDACT_IMAGE_PIXELS
            if scanned
            else pdf.PDF_REDACT_IMAGE_NONE,
            graphics=pdf.PDF_REDACT_LINE_ART_NONE,
        )
        for index, placement in placements.items():
            if placement is None:
                continue
            fragment = fragments[index]
            face = placement.face
            fontname = face.builtin or f"PDFEditorFont{index}"
            if face.buffer:
                while any(font[4] == fontname for font in page.get_fonts()):
                    fontname += "x"
                page.insert_font(fontname=fontname, fontbuffer=face.buffer)
            page.insert_text(
                placement.origin,
                self.value(number, index),
                fontname=fontname,
                fontsize=fragment.size,
                color=fragment.color if not scanned else (0, 0, 0),
                fill_opacity=fragment.opacity if not scanned else 1,
            )

    def preview(self, number, scale):
        with pdf.open(stream=self.source, filetype="pdf") as target:
            self.render(target, number)
            return target[number].get_pixmap(
                matrix=pdf.Matrix(scale, scale), alpha=False
            )

    def export(self, filename):
        with pdf.open(stream=self.source, filetype="pdf") as target:
            for number in sorted(
                {page for page, _ in self.changed | self.graphic_offsets.keys()}
            ):
                self.render(target, number)
            target.save(filename, garbage=3, deflate=True)


def scan_background(page, area):
    pixmap = page.get_pixmap(clip=area + (-2, -2, 2, 2), alpha=False)
    if not pixmap.width or not pixmap.height:
        return (1, 1, 1)
    perimeter = [
        pixmap.pixel(x, y)
        for y in range(pixmap.height)
        for x in range(pixmap.width)
        if x in (0, pixmap.width - 1) or y in (0, pixmap.height - 1)
    ]
    return tuple(statistics.median(channel) / 255 for channel in zip(*perimeter))

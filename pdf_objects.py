import re
from dataclasses import dataclass

import pymupdf as pdf
from pypdf.generic import ContentStream, DecodedStreamObject, FloatObject, NumberObject

PATH_POINTS = {b"m", b"l", b"c", b"v", b"y", b"re"}
PATH_PAINT = {b"S", b"s", b"f", b"F", b"f*", b"B", b"B*", b"b", b"b*"}


@dataclass(frozen=True)
class Graphic:
    label: str
    bounds: pdf.Rect
    transform: pdf.Matrix
    operations: tuple[int, ...]
    annotation: int | None = None

    @property
    def hitbox(self):
        x = max(0, 0.75 - self.bounds.width / 2)
        y = max(0, 0.75 - self.bounds.height / 2)
        return self.bounds + (-x, -y, x, y)


def parse_page(page):
    source = DecodedStreamObject()
    source.set_data(page.read_contents())
    return ContentStream(source, None)


def pdf_array(document, xref, key):
    kind, value = document.xref_get_key(xref, key)
    if kind == "xref":
        value = document.xref_object(int(value.split()[0]))
    if not value.lstrip().startswith("["):
        return ()
    return tuple(
        float(number) for number in re.findall(r"[-+]?(?:\d*\.\d+|\d+\.?\d*)", value)
    )


def graphics_on(page, content):
    transform = page.transformation_matrix
    matrix = pdf.Matrix(1, 1)
    stack = []
    path = []
    drawn = []
    clipped = False
    graphics = []
    images = {"/" + item[7] for item in page.get_images(full=True) if item[-1] == 0}
    forms = {
        "/" + name: xref for xref, name, parent, _ in page.get_xobjects() if parent == 0
    }

    for index, (args, operator) in enumerate(content.operations):
        if operator == b"q":
            stack.append(matrix)
        elif operator == b"Q" and stack:
            matrix = stack.pop()
        elif operator == b"cm":
            matrix = pdf.Matrix(*map(float, args)) * matrix
        elif operator in PATH_POINTS:
            current = matrix * transform
            coords = [float(value) for value in args]
            if operator == b"re":
                x, y, width, height = coords
                coords = [x, y, x + width, y, x, y + height, x + width, y + height]
            drawn.extend(
                pdf.Point(x, y) * current for x, y in zip(coords[::2], coords[1::2])
            )
            path.append((index, current))
        elif operator in (b"W", b"W*"):
            clipped = True
        elif operator == b"n" or operator in PATH_PAINT:
            if (
                drawn
                and operator != b"n"
                and not clipped
                and all(item[1] == path[0][1] for item in path)
            ):
                bounds = pdf.Rect(
                    min(p.x for p in drawn),
                    min(p.y for p in drawn),
                    max(p.x for p in drawn),
                    max(p.y for p in drawn),
                )
                graphics.append(
                    Graphic(
                        "Linia lub kształt",
                        bounds,
                        path[0][1],
                        tuple(i for i, _ in path),
                    )
                )
            path, drawn, clipped = [], [], False
        elif operator in (b"Do", b"INLINE IMAGE"):
            current = matrix * transform
            name = str(args[0]) if operator == b"Do" else ""
            if operator == b"INLINE IMAGE" or name in images:
                graphics.append(
                    Graphic("Obraz", pdf.Rect(0, 0, 1, 1) * current, current, (index,))
                )
            elif name in forms:
                box = pdf_array(page.parent, forms[name], "BBox")
                form = pdf_array(page.parent, forms[name], "Matrix")
                if len(box) == 4:
                    form_matrix = (
                        pdf.Matrix(*form) if len(form) == 6 else pdf.Matrix(1, 1)
                    )
                    bounds = pdf.Rect(box) * form_matrix * current
                    graphics.append(
                        Graphic("Grupa graficzna", bounds, current, (index,))
                    )
    annotations = {
        pdf.PDF_ANNOT_UNDERLINE: "Podkreślenie",
        pdf.PDF_ANNOT_HIGHLIGHT: "Wyróżnienie",
        pdf.PDF_ANNOT_STRIKE_OUT: "Przekreślenie",
        pdf.PDF_ANNOT_SQUIGGLY: "Podkreślenie faliste",
        pdf.PDF_ANNOT_LINE: "Linia",
        pdf.PDF_ANNOT_STAMP: "Stempel",
        pdf.PDF_ANNOT_SQUARE: "Prostokąt",
        pdf.PDF_ANNOT_CIRCLE: "Elipsa",
    }
    for annotation in page.annots(types=tuple(annotations)):
        graphics.append(
            Graphic(
                annotations[annotation.type[0]],
                annotation.rect,
                transform,
                (),
                annotation.xref,
            )
        )
    return graphics


def move_graphics(page, graphics, offsets):
    content = parse_page(page)
    commands = {}
    document = page.parent
    for index, (dx, dy) in offsets.items():
        graphic = graphics[index]
        inverse = ~graphic.transform
        delta = pdf.Point(dx, dy) * inverse - pdf.Point(0, 0) * inverse
        if graphic.annotation is not None:
            for key in ("Rect", "QuadPoints", "L"):
                points = pdf_array(document, graphic.annotation, key)
                if points:
                    shifted = [
                        value + (delta.y if i % 2 else delta.x)
                        for i, value in enumerate(points)
                    ]
                    document.xref_set_key(
                        graphic.annotation,
                        key,
                        "[" + " ".join(f"{n:.8f}" for n in shifted) + "]",
                    )
            continue
        for operation in graphic.operations:
            args, operator = content.operations[operation]
            if operator in PATH_POINTS:
                translated = [
                    FloatObject(float(value) + (delta.y if i % 2 else delta.x))
                    if operator != b"re" or i < 2
                    else value
                    for i, value in enumerate(args)
                ]
                commands[operation] = [(translated, operator)]
            else:
                translation = [NumberObject(n) for n in (1, 0, 0, 1)] + [
                    FloatObject(delta.x),
                    FloatObject(delta.y),
                ]
                commands[operation] = [
                    ([], b"q"),
                    (translation, b"cm"),
                    (args, operator),
                    ([], b"Q"),
                ]
    if commands:
        content.operations = [
            replacement
            for index, item in enumerate(content.operations)
            for replacement in commands.get(index, (item,))
        ]
        xref = document.get_new_xref()
        document.update_object(xref, "<<>>")
        document.update_stream(xref, content.get_data())
        page.set_contents(xref)

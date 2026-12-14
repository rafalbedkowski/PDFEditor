ENGLISH = {
    "O programie": "About",
    "Otwórz PDF…": "Open PDF…",
    "  Otwórz plik": "  Open file",
    "Otwórz PDF": "Open PDF",
    "Zapisz kopię": "Save a copy",
    "Strony": "Pages",
    "Edycja obiektu": "Edit object",
    "Wybierz obiekt na stronie": "Select an object on the page",
    "Kliknij tekst, aby go edytować. Przeciągnij tekst, linię lub obraz, aby go przesunąć.": "Click text to edit it. Drag text, a line or an image to move it.",
    "Przeciągnij zaznaczony obiekt na stronie.": "Drag the selected object on the page.",
    "Przywróć położenie": "Reset position",
    "Czcionka dokumentu": "Document font",
    "Nowa treść": "New text",
    "Zastosuj zmianę": "Apply change",
    "Przywróć oryginał": "Restore original",
    "Dopasuj": "Fit page",
    "Przeciągnij plik tutaj": "Drag a file here",
    "lub wybierz go z dysku": "or choose one from your device",
    "Niezapisane zmiany": "Unsaved changes",
    "Odrzucić niezapisane zmiany?": "Discard your unsaved changes?",
    "Autor": "Author",
    "Licencja": "License",
    "Zamknij": "Close",
    "Nie można otworzyć witryny.": "Could not open the website.",
    "Upuść jeden plik PDF.": "Drop one PDF file.",
    "Dokument PDF": "PDF document",
    "Nie można otworzyć PDF": "Could not open the PDF",
    "Zmienione obiekty  {count}": "Changed objects  {count}",
    "Wykryto skan. Trwa OCR w języku polskim i angielskim…": "Scan detected. Running OCR in Polish and English…",
    "Skan · zakończono OCR · czcionka i tło edytowanych pól są przybliżone": "Scan · OCR complete · edited font and background are approximate",
    "Skan · OCR nie rozpoznał tekstu na tej stronie": "Scan · OCR did not recognize text on this page",
    "Przeciągnij tekst, linię lub obraz, aby zmienić położenie.": "Drag text, a line or an image to reposition it.",
    "Nie można odczytać grafiki na tej stronie. {error}": "Could not read the graphics on this page. {error}",
    "OCR · przybliżony krój i rozmiar": "OCR · approximate font and size",
    "{family} · {size:.1f} pkt": "{family} · {size:.1f} pt",
    "Font osadzony": "Embedded font",
    "Oryginalny font PDF": "Original PDF font",
    "Dopasowany font dołączony": "Matching bundled font",
    "Dopasowany font systemowy": "Matching system font",
    "Zamiennik systemowy": "System substitute",
    "Zamiennik PDF": "PDF substitute",
    "Linia lub kształt": "Line or shape",
    "Obraz": "Image",
    "Grupa graficzna": "Graphic group",
    "Podkreślenie": "Underline",
    "Wyróżnienie": "Highlight",
    "Przekreślenie": "Strikethrough",
    "Podkreślenie faliste": "Squiggly underline",
    "Linia": "Line",
    "Stempel": "Stamp",
    "Prostokąt": "Rectangle",
    "Elipsa": "Ellipse",
    "Obiekt musi pozostać przynajmniej częściowo na stronie.": "Part of the object must remain on the page.",
    "Zapis kopii": "Save a copy",
    "Wybierz inną nazwę niż nazwa pliku źródłowego.": "Choose a name different from the source file.",
    "Zapisano kopię · {name}": "Copy saved · {name}",
    "edycja": "edited",
    "Czcionka {family} nie zawiera znaków: {missing}. Zainstaluj pełną wersję tego kroju lub zmień treść.": "The {family} font lacks these characters: {missing}. Install the full font or change the text.",
    "Zainstaluj czcionkę {family}, aby edytować ten fragment w oryginalnym kroju.": "Install {family} to edit this fragment in its original font.",
    "Brak dostępnej czcionki zawierającej wszystkie wpisane znaki.": "No available font contains all the entered characters.",
    "Dokument jest zabezpieczony hasłem lub nie zawiera stron.": "The document is password-protected or has no pages.",
    "Dokument zawiera pole podpisu. Edycja mogłaby unieważnić podpis.": "The document contains a signature field. Editing could invalidate the signature.",
    "Brakuje modeli OCR. Uruchom setup.ps1, aby pobrać język polski i angielski.": "OCR models are missing. Run setup.ps1 to download the Polish and English models.",
    "Edycja skanu wymaga strony bez obrotu zapisanego w PDF.": "Editing a scan requires a page without PDF rotation.",
    "Ten fragment ma nietypowy kierunek pisma.": "This fragment uses an unsupported writing direction.",
    "Wpisz tekst w jednym wierszu, bez znaków sterujących.": "Enter one line of text without control characters.",
    "Tekst nie mieści się w tym miejscu przy zachowaniu rozmiaru czcionki.": "The text does not fit here at the original font size.",
    "Na stronie skanu przesuń obraz albo edytuj rozpoznany tekst.": "On a scanned page, move the image or edit the recognized text.",
    "Strona zawiera oczekujące redakcje PDF. Usuń je przed edycją tekstu.": "This page contains pending redactions. Remove them before editing text.",
    "Brakuje miejsca. Tekst nachodziłby na inny fragment strony.": "There is insufficient space before adjacent text.",
    "Pola tekstowe nachodzą na siebie. Wybierz fragment o osobnym polu.": "The text boxes overlap. Select a fragment in a separate box.",
}


def translate(language, message, **values):
    template = ENGLISH.get(message, message) if language == "EN" else message
    return template.format(**values) if values else template


class EditorError(ValueError):
    def __init__(self, message, **values):
        self.message = message
        self.values = values
        super().__init__(translate("PL", message, **values))

    def translated(self, language):
        return translate(language, self.message, **self.values)

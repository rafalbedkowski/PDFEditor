# PDF Editor

Lokalny edytor PDF dla Windows, Linuksa i macOS. Możesz kliknąć istniejący tekst, zmienić jego treść i od razu obejrzeć wynik na stronie. Zapis tworzy osobny dokument PDF. Pliki użytkownika pozostają na komputerze.

## Uruchomienie

Rozpakuj archiwum odpowiednie dla systemu i architektury. Wydania zawierają Python, biblioteki i modele OCR, więc po rozpakowaniu działają offline.

- Windows x64 – otwórz `PDF Editor.exe` z rozpakowanego folderu. Pliki z tego folderu stanowią całą aplikację.
- Linux x64 – uruchom plik `PDF Editor` z rozpakowanego katalogu. Pakiet budowany jest na Ubuntu 22.04 i wymaga graficznej sesji systemowej oraz zgodnych bibliotek systemowych.
- macOS (Apple Silicon lub Intel) – otwórz `PDF Editor.app`. Automatyczny proces tworzy pakiet bez podpisu Developer ID i notaryzacji Apple.

### Testowanie w katalogu projektu na Windows

Gdy polityka Application Control blokuje uruchomienie wygenerowanego EXE, interfejs można przetestować z lokalnego środowiska Pythona. Kliknij dwukrotnie `Uruchom-test-Windows.cmd` lub uruchom w PowerShell:

```powershell
.\.venv\Scripts\python.exe .\app.py
```

W świeżej kopii projektu `setup.ps1` instaluje wcześniej środowisko testowe i modele OCR. Ta ścieżka sprawdza funkcjonalność aplikacji. Test samodzielnego EXE wymaga komputera lub środowiska, którego polityka zezwala na uruchomienie pakietu.

## Budowanie pakietów

Użyj Pythona 3.12 z Tkinterem i uruchom poniższe polecenia w systemie, dla którego budujesz pakiet:

```text
python -m pip install -r requirements-build.txt
python build_release.py
```

Skrypt pobiera i sprawdza modele OCR, buduje pakiet i uruchamia test edycji PDF oraz OCR z gotowego pliku wykonywalnego. Archiwum trafia do `release/`.

W repozytorium GitHub proces **Desktop builds** można wywołać ręcznie w zakładce Actions. Uruchamia się także po wypchnięciu tagu `v*`. Buduje osobno na Windows, Ubuntu i dwóch architekturach macOS. Archiwa są dostępne jako artefakty danego uruchomienia.

## Edycja

1. Otwórz PDF, wybierz stronę na pasku miniatur i kliknij tekst na podglądzie. Przycisk **Dopasuj** mieści całą stronę w obszarze podglądu.
2. Wpisz nową treść i wybierz **Zastosuj**. Panel pokazuje nazwę i rozmiar oryginalnego kroju oraz czcionkę wybraną do podmiany.
3. Wybierz **Zapisz kopię**, aby wyeksportować PDF.

Plik PDF możesz też upuścić na okno aplikacji. Dłuższe lub krótsze kwoty i wartości liczbowe zachowują prawą krawędź. Aby przesunąć fragment, przeciągnij jego zaznaczenie na stronie. **Przywróć oryginał** cofa zmianę treści i położenia. Informacje o wersji są pod przyciskiem **O programie**.

Przełącznik **PL / EN** zmienia język interfejsu bez zamykania dokumentu. OCR nadal korzysta równocześnie z polskiego i angielskiego.

Kliknij i przeciągnij na stronie także obraz, linię, kształt wektorowy lub podkreślenie zapisane jako linia bądź adnotacja PDF. Osadzony obiekt typu Form przesuwa się jako grupa. Grafikę stanowiącą część skanu można przesunąć wraz z całym obrazem. **Przywróć położenie** cofa przesunięcie zaznaczonej grafiki.

Edytor w pierwszej kolejności próbuje użyć osadzonego kroju lub oryginalnego standardowego fontu PDF, o ile zawiera potrzebne glify. Gdy osadzony podzbiór nie zawiera potrzebnych znaków, szuka tego samego kroju i odmiany w dołączonych fontach lub w systemie. Jeśli ich nie znajdzie, pokazuje komunikat i zachowuje dotychczasową treść. W cyfrowym PDF zachowuje rozmiar i kolor tekstu oraz położenie wiersza, dopóki samodzielnie go nie przesuniesz. Edycja obejmuje poziome fragmenty. Nowa treść musi mieścić się na stronie oraz pomiędzy sąsiednimi fragmentami. Edytor nie zawija tekstu i nie przebudowuje akapitów.

Na stronie bez widocznego tekstu, na której duży obraz zajmuje co najmniej 40% powierzchni, edytor uruchamia OCR podczas wyświetlania. Na skanie podmienia obszar obrazu, dobierając przybliżony rozmiar czcionki i odtwarzając jednolity kolor tła na podstawie otoczenia. Przy wzorach i nierównym tle podmiana może być widoczna. Automatyczne OCR dotyczy całych stron. Skan osadzony obok zwykłego tekstu na jednej stronie wymaga osobnej obsługi.

## Biblioteki

PDF Editor jest udostępniany przez cloudWebium / Rafała Będkowskiego na licencji [GNU AGPLv3](LICENSE). Zobacz również [politykę prywatności](PRIVACY.md).

Projekt używa PyMuPDF, które jest dostępne na licencji AGPL lub komercyjnej, i fontTools na licencji MIT. Pakiety zawierają fonty Inter 3.19, DejaVu Sans i DejaVu Sans Mono, aby zachować te kroje przy znakach brakujących w podzbiorze osadzonym w PDF. Licencje fontów znajdują się w `assets/fonts/`.

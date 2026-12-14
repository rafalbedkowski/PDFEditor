# cloudWebium PDF Editor w Microsoft Store

Zbuduj i przetestuj samodzielny pakiet Windows w Pythonie 3.12. Skrypt pakujący używa trzech wartości ze strony **Product identity** w Partner Center oraz publicznego adresu kodu źródłowego odpowiadającego wydaniu.

```powershell
.\.venv\Scripts\python.exe build_release.py
.\packaging\windows\Build-StoreRelease.ps1 -AppDirectory 'dist/PDF-Editor-Windows-x64/PDF Editor' -IdentityName '<Name>' -Publisher '<Publisher>' -PublisherDisplayName '<PublisherDisplayName>' -SourceUrl '<URL do tagu źródłowego>'
```

W razie potrzeby podaj `-Sdk` z katalogiem zawierającym `makeappx.exe`. Opcja `-ValidateOnly` używa tożsamości testowej i tworzy pakiet oznaczony `DO-NOT-SUBMIT`. Wersja sklepu trafia do `release/store/submission`. Skrypt rozpakowuje gotowy MSIX, porównuje jego pliki z plikami wejściowymi i zapisuje sumę SHA-256.

## Krótki opis PL

Edytuj tekst i przesuwaj obiekty w PDF. Rozpoznawaj tekst na skanach lokalnie po polsku i angielsku.

## English short description

Edit text and move objects in PDFs. Recognize text in scanned pages locally in Polish and English.

## Uwagi do certyfikacji

This Win32 PDF editor uses the `runFullTrust` capability to open files selected by the user, render and edit them locally, and write a separate PDF copy to the chosen destination. No account or network connection is needed to edit a document or run OCR. Open a digital PDF to edit text or move graphics, or open a scanned PDF to exercise built-in OCR. The PL/EN selector changes the interface language.

[Polityka prywatności](../../PRIVACY.md) · [Kod i licencja AGPLv3](../../README.md)

import argparse
import platform
import shutil
import subprocess
import sys
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parent
NAME = "PDF Editor"
MODELS = {
    "eng": "7d4322bd2a7749724879683fc3912cb542f19906c83bcc1a52132556427170b2",
    "pol": "c4476cdbc0e33d898d32345122b7be1cbf85ace15f920f06c7714756e1ef79b2",
}


def prepare_models():
    directory = ROOT / "tessdata"
    directory.mkdir(exist_ok=True)
    for language, checksum in MODELS.items():
        file = directory / f"{language}.traineddata"
        if file.is_file() and sha256(file.read_bytes()).hexdigest() == checksum:
            continue
        url = f"https://raw.githubusercontent.com/tesseract-ocr/tessdata_fast/4.1.0/{file.name}"
        with urlopen(url, timeout=60) as response:
            data = response.read()
        if sha256(data).hexdigest() != checksum:
            raise RuntimeError(f"Suma kontrolna modelu {language} jest niezgodna.")
        file.write_bytes(data)
    license_path = directory / "LICENSE"
    if not license_path.is_file():
        with urlopen(
            "https://raw.githubusercontent.com/tesseract-ocr/tessdata_fast/4.1.0/LICENSE",
            timeout=60,
        ) as response:
            license_path.write_bytes(response.read())
    return directory


def release(build_only=False, dist_dir=None):
    tessdata = prepare_models()
    system = platform.system()
    machine = platform.machine().lower()
    architecture = {"amd64": "x64", "x86_64": "x64", "aarch64": "arm64"}.get(
        machine, machine
    )
    name = f"PDF-Editor-{system}-{architecture}"
    dist = (ROOT / dist_dir).resolve() if dist_dir is not None else ROOT / "dist" / name
    workdir = ROOT / "build" / name
    output = ROOT / "release"
    output.mkdir(exist_ok=True)
    command = [
        sys.executable,
        "-m",
        "PyInstaller",
        "--noconfirm",
        "--onedir",
        "--name",
        NAME,
        "--specpath",
        str(workdir),
        "--workpath",
        str(workdir / "work"),
        "--distpath",
        str(dist),
        "--add-data",
        f"{tessdata}:tessdata",
        "--add-data",
        f"{ROOT / 'assets' / 'fonts'}:assets/fonts",
        "--add-data",
        f"{ROOT / 'assets' / 'drop-artwork.svg'}:assets",
        "--collect-data",
        "tkinterdnd2",
        "--copy-metadata",
        "PyMuPDF",
        "--copy-metadata",
        "fonttools",
        "--copy-metadata",
        "pypdf",
    ]
    if system in {"Windows", "Darwin"}:
        command.append("--windowed")
    if system == "Darwin":
        command.extend(["--osx-bundle-identifier", "local.pdfeditor.desktop"])
    subprocess.run([*command, str(ROOT / "app.py")], check=True, cwd=ROOT)

    if system == "Darwin":
        bundle = dist / (NAME + ".app")
        executable = bundle / "Contents" / "MacOS" / NAME
    else:
        bundle = dist / NAME
        executable = bundle / (NAME + ".exe" if system == "Windows" else NAME)
    notices = bundle / "Contents" / "Resources" if system == "Darwin" else bundle
    if system != "Darwin":
        shutil.copyfile(ROOT / "LICENSE", notices / "LICENSE.txt")
        (notices / "SOURCE.txt").write_text(
            "PDF Editor (GNU AGPLv3): https://github.com/rafalbedkowski/PDFEditor\n"
            "PyMuPDF 1.26.7: https://pypi.org/project/PyMuPDF/1.26.7/#files\n",
            encoding="utf-8",
        )
    if not build_only:
        with TemporaryDirectory() as work:
            report = Path(work) / "smoke-test.txt"
            subprocess.run(
                [str(executable), "--smoke-test", str(report)],
                check=True,
                timeout=120,
                cwd=work,
            )
            if report.read_text(encoding="utf-8").strip() != "OK":
                raise RuntimeError("Pakiet nie przeszedł testu PDF i OCR.")

    archive = output / name
    if system == "Darwin":
        subprocess.run(
            ["ditto", "-c", "-k", "--keepParent", str(bundle), str(archive) + ".zip"],
            check=True,
        )
    else:
        shutil.make_archive(
            str(archive),
            "zip" if system == "Windows" else "gztar",
            root_dir=bundle.parent,
            base_dir=bundle.name,
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Zbuduj przenośny pakiet PDF Editor.")
    parser.add_argument(
        "--build-only",
        action="store_true",
        help="Utwórz archiwum bez uruchamiania programu.",
    )
    parser.add_argument(
        "--dist-dir", type=Path, help="Katalog plików wykonywalnych przed spakowaniem."
    )
    arguments = parser.parse_args()
    release(arguments.build_only, arguments.dist_dir)

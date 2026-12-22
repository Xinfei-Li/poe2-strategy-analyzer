"""Optional one-time icon download for personal use. See README for rights."""
import argparse
from pathlib import Path
import shutil
import subprocess

BASE = "https://cdn.poe2db.tw/image/Art/2DItems/Currency/"
ICONS = {"divine": "CurrencyModValues", "chaos": "CurrencyRerollRare",
         "exalted": "CurrencyAddModToRare"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    directory = parser.parse_args().directory
    curl = shutil.which("curl")
    if not curl:
        parser.error("Install curl first.")
    directory.mkdir(parents=True, exist_ok=True)
    for name, asset in ICONS.items():
        path = directory / (name + ".webp")
        if path.exists():
            print("Skipping existing", path)
            continue
        image = subprocess.run(
            [curl, "-q", "-fsS", "--max-time", "30", "--max-filesize", "1048576",
             BASE + asset + ".webp"], check=True, stdout=subprocess.PIPE,
        ).stdout
        if (len(image) < 20 or image[:4] != b"RIFF" or image[8:12] != b"WEBP"
                or int.from_bytes(image[4:8], "little") + 8 != len(image)):
            parser.error(f"Invalid WebP for {name}")
        with path.open("xb") as output:
            output.write(image)
        print("Saved", path)


if __name__ == "__main__":
    main()

"""Fetch only the immutable challenge release. No archive paths are trusted."""

import sys
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from urllib.request import urlopen
from zipfile import ZipFile

URL = "https://d2ufls9ug2ki79.cloudfront.net/uploaded/1797833337810-zippto_night_owl_v1.1.zip"
DIGEST = "51695f151f550dbf3268389acac242c2fae7973002977125c353b34df342946e"
RAW = Path("data/raw")


def extract(path=None):
    blob = Path(path).read_bytes() if path else urlopen(URL, timeout=90).read()
    if sha256(blob).hexdigest() != DIGEST:
        raise ValueError("Unexpected release. Inspect before use.")
    RAW.mkdir(exist_ok=True, parents=True)
    with ZipFile(BytesIO(blob)) as z:
        for entry in z.namelist():
            target = RAW / Path(entry).name
            data = z.read(entry)
            if target.exists():
                if target.read_bytes() != data:
                    raise ValueError(f"Local changes in {entry}")
            else:
                target.write_bytes(data)


if __name__ == "__main__":
    extract(*sys.argv[1:])

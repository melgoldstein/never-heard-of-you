"""Step 0: download the public data. Works the same in every shell.

    python make/download.py WORK_FOLDER

Wikidata5M: https://doi.org/10.5281/zenodo.5546383 (CC BY 4.0), 168 MB. Its file with the names is not in that record; it comes from a public copy, 197 MB.
Natural Earth: the outlines of the continents (public domain), 0.1 MB.
"""
import pathlib
import sys
import urllib.request

FILES = {
    "wikidata5m_transductive.tar.gz": "https://zenodo.org/records/5546383/files/wikidata5m_transductive.tar.gz",
    "wikidata5m_alias.tar.gz": "https://huggingface.co/datasets/intfloat/wikidata5m/resolve/main/wikidata5m_alias.tar.gz",
    "ne_110m_land.geojson": "https://raw.githubusercontent.com/nvkelso/natural-earth-vector/master/geojson/ne_110m_land.geojson"}


def main(work):
    work.mkdir(parents=True, exist_ok=True)
    for name, address in FILES.items():
        if (work / name).exists():
            print(f"{name}: already here")
            continue
        part = work / (name + ".part")
        with urllib.request.urlopen(urllib.request.Request(address, headers={"User-Agent": "python"}), timeout=60) as reply, part.open("wb") as out:
            while block := reply.read(1 << 20):
                out.write(block)
        part.replace(work / name)
        print(f"{name}: {(work / name).stat().st_size / 1e6:.1f} MB", flush=True)


if __name__ == "__main__":
    main(pathlib.Path(sys.argv[1]))

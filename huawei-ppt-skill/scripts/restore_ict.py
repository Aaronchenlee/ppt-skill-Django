"""Reassemble the packaged ICT deck offline without replacing user files."""
from pathlib import Path
from hashlib import sha256

SOURCE = Path(__file__).resolve().parents[1] / "assets" / "Huawei-ICT-2025-Native.pptx"
DIGEST = "08c41cc9fc9715872c308dd28c58dc832b32f51ef86b6fbc304969ea202a1ea8"

def restore():
    if SOURCE.exists():
        if sha256(SOURCE.read_bytes()).hexdigest() != DIGEST:
            raise ValueError(f"Different file at {SOURCE}. Preserved without changes.")
        return SOURCE
    parts = [SOURCE.with_name(SOURCE.name + f".part{i:02}") for i in range(2)]
    data = b"".join(p.read_bytes() for p in parts)
    if sha256(data).hexdigest() != DIGEST:
        raise ValueError("ICT asset checksum mismatch. Download both parts again.")
    with SOURCE.open("xb") as out:
        out.write(data)
    return SOURCE

if __name__ == "__main__":
    print(restore())

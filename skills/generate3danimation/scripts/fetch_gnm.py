"""Download and verify the five Google v4 files used by prepare_face.py."""
import argparse
from hashlib import sha256
from http.client import HTTPException
import os
from pathlib import Path
import tempfile
from urllib.request import urlopen


# Local name, upstream path under huggingface.co/google, byte count, SHA-256.
FILES = (
    ("gnm_head.npz", "gnm-v4/resolve/main/v4_0/gnm_head.npz", 53_838_789,
     "89bfb586614cf9baf7afbbe552877d6e96ea9d1877117fb8d01ebca0b0a2fc44"),
    ("gnm_openxr_head.npz", "gnm-v4/resolve/main/v4_0/gnm_openxr_head.npz", 33_613_623,
     "92b12b276fa9612c529ff58ff68847691ba31ec3551f498f8f7e32a5dc544229"),
    ("glr/metadata.json", "glr-v4/resolve/main/v4_0/tflite/glr_head_small/metadata.json", 74_506,
     "6e3426d4e9d84eeef0fc6fd29b00ed01ce7ea57d7da85e729a00c16bf41102b2"),
    ("glr/model.tflite", "glr-v4/resolve/main/v4_0/tflite/glr_head_small/model.tflite", 33_359_088,
     "3bc19356b095dd4973e9781c771eb0838787f7dc5c3e1544b56c7670d01cb174"),
    ("gmr/model.tflite", "gmr-v4/resolve/main/v4_0/tflite/gmr_head/model.tflite", 1_872_660_656,
     "6ad55f8ce0404940b7ac1da758ec7a663f7b433de20f6d3146c41506ddf7e877"),
)


def verify(stream, name, size, expected, output=None):
    digest = sha256()
    count = 0
    milestone = 10
    while chunk := stream.read(1024 * 1024):
        count += len(chunk)
        if count > size:
            raise ValueError(f"{name} exceeds the expected {size} bytes")
        digest.update(chunk)
        if output is not None:
            output.write(chunk)
            if size > 100_000_000 and milestone < 100 and count * 100 >= size * milestone:
                print(f"  {milestone}%", flush=True)
                milestone += 10
    if count != size or digest.hexdigest() != expected:
        raise ValueError(f"{name} failed size or SHA-256 verification")


def fetch(root):
    missing = []
    for name, remote, size, digest in FILES:
        target = root / name
        if not target.resolve().is_relative_to(root) or target.is_symlink():
            raise ValueError(f"Unexpected linked model path {target}")
        if not target.exists():
            missing.append((name, remote, size, digest))
            continue
        if not target.is_file():
            raise ValueError(f"Expected a regular file at {target}")
        with target.open("rb") as stream:
            verify(stream, name, size, digest)
        print(f"Reusing verified {name}", flush=True)

    for name, remote, size, digest in missing:
        target = root / name
        target.parent.mkdir(parents=True, exist_ok=True)
        print(f"Downloading {name} ({size:,} bytes)", flush=True)
        url = f"https://huggingface.co/google/{remote}?download=true"
        with tempfile.TemporaryDirectory(dir=target.parent, prefix=".gnm-") as temp:
            staged = Path(temp) / target.name
            with urlopen(url, timeout=120) as source, staged.open("xb") as output:
                verify(source, name, size, digest, output)
            # Both operations fail if another process created the destination.
            if os.name == "nt":
                staged.rename(target)
            else:
                os.link(staged, target)
        print(f"Verified {name}", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--models", type=Path, required=True,
                        help="Local model directory (about 2 GB for a fresh install)")
    root = parser.parse_args().models.expanduser().resolve()
    try:
        fetch(root)
    except (OSError, HTTPException, ValueError) as exc:
        parser.exit(1, f"Model setup failed. {exc}\nExisting files kept in {root}. "
                       "Use a fresh --models directory if a file differs.\n")
    print(f"All five files verified in {root}")


if __name__ == "__main__":
    main()

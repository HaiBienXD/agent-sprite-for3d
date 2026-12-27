"""Compatibility entry point for the original Moonlit Duel sound effects."""
from pathlib import Path
import sys


if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "skills/generate3danimation/scripts"))
    from duel.foley import main
    main()

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))

from thu_linh_kien import build  # noqa: E402


def test_only_known_commands_are_built():
    assert build("unlock", cid="t1") == ("lab/cabB/cmd", json.dumps({"action": "unlock", "cid": "t1"}))
    assert build("servo", "999") == ("lab/kioskA/cmd", "servo 180")
    assert build("weights") == ("lab/kioskA/cmd", "weights")
    for name, angle in (("ota", ""), (None, ""), ("servo", "abc")):
        with pytest.raises((KeyError, ValueError)):
            build(name, angle)

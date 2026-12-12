"""C1 independent process. Run from the repository root with local test dependencies."""

import runpy
import sys


class Block:
    def find_spec(self, fullname, *args):
        if fullname.split(".")[0] == "mujoco":
            raise AssertionError(fullname)


if __name__ == "__main__":
    sys.meta_path.insert(0, Block())
    checks = runpy.run_path("tests/test_information.py")
    checks["test_sequence"]()
    checks["test_e85_e86"]()
    assert "mujoco" not in sys.modules
    print("C1 passed")

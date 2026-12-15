"""Read-only environment and smoke-test check; no network or orders."""
import pathlib
import sys
import unittest
import tomllib

ROOT = pathlib.Path(__file__).resolve().parent

def main():
    print("Python:", sys.version)
    for role in ("researcher", "strategist", "verifier", "risk_officer"):
        path = ROOT / ".codex" / "agents" / (role + ".toml")
        with path.open("rb") as f:
            config = tomllib.load(f)
        if config.get("name") != role or not config.get("developer_instructions") or not config.get("description"):
            raise ValueError(f"Invalid role: {role}")
        print("Role configuration parsed:", role)
    suite = unittest.defaultTestLoader.discover(str(ROOT / "tests"))
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    return 0 if result.wasSuccessful() and result.testsRun > 0 else 1

if __name__ == "__main__":
    sys.exit(main())

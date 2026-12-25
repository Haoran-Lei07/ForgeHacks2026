import os

os.environ["FORGE_MODE"] = "test"
os.environ.pop("FORGE_DEMO_C_PORT", None)

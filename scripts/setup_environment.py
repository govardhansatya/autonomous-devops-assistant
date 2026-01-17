"""Seed mock_data without GitPython."""
from pathlib import Path
from src.setup_data import ensure_mock_data

if __name__ == "__main__":
    info = ensure_mock_data(Path(__file__).resolve().parents[1])
    print("Mock data ensured:")
    for k, v in info.items():
        print(f" - {k}: {v}")

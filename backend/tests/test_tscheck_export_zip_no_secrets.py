"""Criterion: package contains no secrets - no .env file, no 'sk-emergent' strings."""
import pathlib
import zipfile

ZIP_PATH = pathlib.Path(__file__).resolve().parents[2] / "exports" / "BrokerZero_v3_20261218.zip"


def test_export_zip_contains_no_env_file():
    with zipfile.ZipFile(ZIP_PATH) as z:
        names = z.namelist()
        env_files = [n for n in names if n.rsplit("/", 1)[-1] == ".env"]
        assert env_files == [], f"found .env files inside zip: {env_files}"
        # .env.example is fine and expected to exist is not mandatory, but if present should not be .env itself
        assert any(n.endswith("backend/README.md") for n in names), "README.md missing from package"
        assert any(n.endswith("brokerzero_model_v3.joblib") for n in names), "model artifact missing from package"


def test_export_zip_contains_no_sk_emergent_secret():
    with zipfile.ZipFile(ZIP_PATH) as z:
        offenders = []
        for n in z.namelist():
            if n.endswith("/"):
                continue
            try:
                data = z.read(n)
            except Exception:
                continue
            if b"sk-emergent" in data:
                offenders.append(n)
        assert offenders == [], f"files containing 'sk-emergent' secret: {offenders}"

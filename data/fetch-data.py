from pathlib import Path

from huggingface_hub import hf_hub_download

repo_id = "capitalone/PersonaLedger"
repo_type = "dataset"
project_data_dir = Path(__file__).resolve().parent
cache_dir = Path("/tmp/uu-persona-ledger-dashboard-hf-cache")
cache_dir.mkdir(parents=True, exist_ok=True)

files_to_download = {
    "personas.parquet": "raw_generation/normal/personas.parquet",
    "transactions.parquet": "raw_generation/normal/transactions.parquet",
}

for target_name, remote_path in files_to_download.items():
    fetched_path = hf_hub_download(
        repo_id=repo_id,
        repo_type=repo_type,
        filename=remote_path,
        cache_dir=str(cache_dir),
    )

    destination = project_data_dir / target_name
    destination.write_bytes(Path(fetched_path).read_bytes())

raw_root = project_data_dir / "raw_generation"
if raw_root.exists():
    for path in sorted(raw_root.rglob("*"), reverse=True):
        if path.is_file() or path.is_symlink():
            path.unlink()
        elif path.is_dir():
            path.rmdir()
    raw_root.rmdir()

print(f"Downloaded files to {project_data_dir}")
# Source workbooks

The pipeline copies the four supplied SMT2020 workbooks into this folder and records their SHA-256 hashes in `outputs/source_manifest.json`.

Excel files are excluded from Git. To reproduce the analysis, supply your own copy of the original `SMT_2020 - Final` folder:

```bash
python3 src/project.py --source '/path/to/SMT_2020 - Final' --rebuild
```

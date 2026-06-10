# Validation Snapshot

The included package-contract example validates as a grade-A DataForge package.

Command:

```bash
python -m services.sima_data.dataforge --root services/sima_data package validate services/sima_data/examples/saas_growth_package --json
```

Expected result:

```json
{
  "valid": true,
  "score": 100,
  "grade": "A",
  "issues": []
}
```

Validation checks include:

- required package files
- manifest shape
- table availability
- data dictionary presence
- license presence
- synthetic data statement
- row/file consistency where applicable

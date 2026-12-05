# Rend runnable examples

The [example tutorials](../docs/examples/index.md) start with an engineering or research question and walk through preparing data, configuring Rend, interpreting the candidate models and applying a result.

[Install the Rend wheel](../docs/usage.md), save a tutorial's CSV and Python script in the same folder, then run the script from that folder.

```powershell
python treloar.py
```

The script prints the HTML report path. For a compatible input of your own, set `CSV` in the script and confirm the units and profile using the [CSV specification](../docs/csv.md).

From a source checkout, `python scripts/run_examples.py` runs the full set and saves the reports and input snapshots under `results/example_workflows/`.

The original example scripts are [MIT licensed](LICENSE.txt). See the [dataset register](data/README.md) for individual data licenses.

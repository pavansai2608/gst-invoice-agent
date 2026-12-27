# Training run of 27 December 2026 (synthetic data)

Made by `finetune/train_qwen_lora.ipynb` on a free Colab T4, commit `5645d00`.

| File | What it is |
|---|---|
| `training_settings.json` | Model, seed, settings, data checksums, package versions, time and losses |
| `log_history.json` | Training and validation loss by step |
| `loss_curve.png` | The same as a picture |
| `adapter_check.json` | Answers of the saved adapter, loaded in a new process, for 5 validation invoices |

**The batch settings were not what was used.** `training_settings.json` records the configured
`batch_size` 4 and `gradient_accumulation_steps` 2. Unsloth packs short examples together by
default and printed: "1500 documents -> 293 packed rows. Batch size x gradient accumulation
4 x 2 -> 1 x 1 keeps about 5.1 documents per optimizer step (293 steps per epoch)", 879 steps in
all. The notebook now also saves the values the trainer used.

All 5 answers are schema-valid. Against the labels, 3 are fully right, one has 1 wrong field and one
has 2. Five examples are a sanity check, not an evaluation.

The adapter itself (about 74 MB) is not committed. It is in the zip the notebook downloads.

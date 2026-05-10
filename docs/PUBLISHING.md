# GitHub Publishing Checklist

Before publishing this project, keep the repository code-focused and avoid uploading local runtime artifacts.

## Include

- `README.md`
- `docs/POSTMORTEM.md`
- `docs/RESUME_SNIPPET.md`
- `code/agent_diy/`
- `code/agent_ppo/`
- `code/conf/`
- `scripts/`
- `kaiwu.json` / `code/kaiwu.json`
- `train_test.py` / `code/train_test.py`

## Exclude

- `train/`
- `dev/`
- `ckpt/`
- `agent_diy/ckpt/`
- `code/agent_diy/ckpt/`
- `.kaiwu.sign`
- `license.dat`
- `*.pkl`, `*.zip`, `*.log`

These files contain local training outputs, checkpoints, replay artifacts, or platform-specific local files.

## Config Note

The public `configure_app.toml` files have `preload_model = false` so the repository can run without private checkpoint files. For local continuation training, restore:

```toml
preload_model = true
preload_model_dir = "agent_diy/ckpt"
preload_model_id = <your_checkpoint_step>
```

and place the corresponding `model.ckpt-<step>.pkl` in `code/agent_diy/ckpt/`.

## Suggested Git Commands

```powershell
git init
git add .gitignore README.md docs code scripts kaiwu.json train_test.py
git commit -m "release gorge chase lstm sac agent"
```

Then create an empty GitHub repository and push:

```powershell
git branch -M main
git remote add origin <your_repo_url>
git push -u origin main
```


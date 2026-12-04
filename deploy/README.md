# CachyOS deployment preparation: HRM-Text + OpenSWE / Robin

This directory contains **deployment tooling only**. HRM-Text and the separately cloned Robin tree are unmodified. Ansible is the orchestrator; the GitHub Actions workflow uses PowerShell as its default shell and runs Ansible inside the official `cachyos/cachyos:latest` image. The image's first build uses exec-form pacman instructions to bootstrap Ansible, with no Bash or script-based Dockerfile commands.

## Immutable source provenance

| Project | Upstream repository | Pinned commit |
| --- | --- | --- |
| HRM-Text | https://github.com/sapientinc/HRM-Text | `aaa948ea674fd84b7bc455c9cfb455ecfefdf914` |
| Robin | https://github.com/langchain-ai/open-swe | `4d6e81b2320800371a96661a70b4e22a4ef3124c` |

`verify_sources.py` compares the checked-out bytes against the corresponding pinned Git objects using SHA-256, rejects missing/added source paths, and exports `deploy/reports/source-hashes.json`. HRM-Text's pre-existing application, model, config, evaluation and Docker files are covered; `.github` and the new `deploy` directory are intentionally outside the application-source comparison. Robin's entire tracked tree is checked. The verifier is run again after optional dependency installation.

A pinned source commit is reproducible, but it does not prove that the *latest* upstream commit is equivalent. Update upstream pins explicitly after independent review; never silently follow moving branches.

## GitHub Actions

The workflow uses an Ubuntu-hosted **Docker host** because GitHub's hosted runners do not offer a native CachyOS `runs-on` image. All provisioning and source verification execute within `cachyos/cachyos:latest`. The top-level GitHub Actions shell is `pwsh`; no workflow step uses Bash.

Pushes validate source and provisioning without downloading gigabytes of weights. **Workflow dispatch** enables `download_weights` by default, downloading `sapientinc/HRM-Text-1B` inside the Actions container **only**. The weight download is not part of source verification and is never performed on the user's machine. CI is not a GPU inference or production-readiness test.

## Run on a CachyOS machine

Bootstrap Ansible once using your package manager, then run the following in a PowerShell terminal from the HRM-Text repository root:

```powershell
ansible-galaxy collection install -r deploy/ansible/requirements.yml
$env:HRM_WEIGHTS_PATH = "$HOME/Models/HRM-Text-1B"
ansible-playbook --inventory localhost, --connection local deploy/ansible/site.yml
```

By default, the playbook installs CachyOS host packages, clones Robin at the pinned commit, checks the local model directory (without downloading anything), and writes SHA-256 attestations. It does **not** modify either application's source files. Set `ROBIN_CHECKOUT` to change the separate clone location.

To install the local HRM model-loading dependencies, set `HRM_INSTALL_DEPENDENCIES=true`. This installs a separate Python environment with PyTorch, Transformers, Accelerate and safetensors. It does **not** start a model API server, and the original HRM-Text's FlashAttention-3 training requirements are **not** assumed to work on an Ampere GPU.

To install Robin's Python dependencies, first supply a separately acquired, compatible Managed Deep Agents SDK checkout via `MDA_SDK_PATH`, then set `ROBIN_INSTALL_DEPENDENCIES=true`. The playbook links that SDK **beside** Robin as the current upstream `pyproject.toml` requires; it never alters Robin source. The upstream SDK is not included in Robin's public Git repository.

## Deployment prerequisites that cannot be inferred or fabricated

Robin requires **Managed Deep Agents**, a LangSmith LLM Gateway with provider access, PostgreSQL, a GitHub App, Slack app credentials, session secrets and a reachable callback origin. Its backend refuses to start without `MDA_RUNTIME_URL` and `REMOTE_RUNTIME_TOKEN_SECRET`. The upstream agent's model choice is routed through the gateway, not an arbitrary local checkpoint file; changing `DEFAULT_MODEL_ID` does not bypass this requirement.

The HRM-Text checkpoint must first be exposed through a **compatible serving endpoint** supported by the gateway (and tested for the chat and tool-use semantics required by Robin). HRM-Text's upstream README still describes native vLLM support as in progress. Neither a serving endpoint nor Robin integration is asserted here without testing. This is a **reproducible provisioning and integrity baseline**, not a claim that the full integrated agent has been deployed.

Do not expose a `langgraph dev` backend directly to the public internet: its local development APIs are not a production authentication boundary. Follow upstream Robin's installation and security requirements, including its shared GitHub App access model.

### Reference documentation

- [Robin team installation](https://github.com/langchain-ai/open-swe/blob/main/docs/INSTALLATION.md)
- [Robin local development](https://github.com/langchain-ai/open-swe/blob/main/docs/DEVELOPMENT.md)
- [Robin Managed Deep Agents runtime](https://github.com/langchain-ai/open-swe/blob/main/mda/README.md)
- [HRM-Text checkpoints and model requirements](https://github.com/sapientinc/HRM-Text)
- [CachyOS container image](https://github.com/CachyOS/docker)

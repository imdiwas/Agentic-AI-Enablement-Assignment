# Start here

Deployment instructions are in **[infrastructure/terraform/README.md](infrastructure/terraform/README.md)**.

Short version (from the repository root, after `aws sts get-caller-identity` works):

```bash
# Git Bash: activate the project venv once per terminal
source .venv/Scripts/activate

cd infrastructure/terraform && terraform init
terraform apply -target=aws_ecr_repository.agent -target=aws_ecr_repository.embedding
cd ../.. && python scripts/build_images.py
cd infrastructure/terraform && terraform apply
cd ../.. && python scripts/post_deploy.py
```

Run the Python scripts from the activated `.venv`, not the system Python. Windows has no built-in time zone database, so the seed step fails with `ZoneInfoNotFoundError: 'No time zone found with key America/New_York'` unless the `tzdata` package from `requirements-dev.txt` is installed. If you have no `.venv` yet, create it with `python -m venv .venv` and `.venv/Scripts/pip install -r requirements-dev.txt`.

Run the offline tests at any time (no AWS needed):

```bash
.venv\Scripts\python -m pytest
```

Stop the vector database when you are not testing: `python scripts/env.py stop`.


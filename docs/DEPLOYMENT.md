# Running it on AWS (notes only)

**Nothing here has been deployed or tried on AWS.** These notes are a plan for one small business.
The images were built and run locally on arm64, and the external-database Compose file was run
against a Postgres outside Compose. The email intake (n8n) is not
covered: it has only been run on one computer, with a test Google account.

## Shape

| Part | AWS service |
|---|---|
| Backend and review screen | One EC2 `t4g.small` (arm64) running Docker Compose |
| Database, including original files | RDS for PostgreSQL 17, `db.t4g.micro`, not publicly accessible |
| Secrets | Secrets Manager |
| HTTPS | Caddy on the instance, with automatic certificates |
| Model | Gemini API, over the internet |

After a test run with local containers the backend used about 160 MiB of memory and the review screen
about 140 MiB. OCR peaks were not measured. The fine-tuned model is not used, so no GPU is needed.

## Network

- Instance security group: inbound 80 and 443 only. No SSH; use Systems Manager Session Manager.
- Require IMDSv2 with a hop limit of 1, so that containers cannot use the instance's role.
- Database security group: inbound 5432 only from the instance's security group.

## Secrets

Store the whole `.env` file as the value of one secret. On the instance:

```bash
umask 077   # so the file is never readable by other users
aws secretsmanager get-secret-value --secret-id gst-invoice-agent/env \
    --query SecretString --output text > .env
```

Give the instance role `secretsmanager:GetSecretValue` on that secret only. Use new values for
`API_KEY` and the database password, not the ones from development.

## Database and storage

Uploaded files are stored in Postgres, so the database is the only storage. Turn on encryption for
the database and the instance disk: they hold original invoices. Allow for the size of
your files: 10,000 invoices of 200 KB each is about 2 GB.

Set `POSTGRES_HOST` to the RDS endpoint and start without the local database:

```bash
docker compose -f infra/docker-compose.aws.yml up --build -d --wait
```

The backend applies database migrations when it starts. The driver uses TLS when the server offers
it but does not check the certificate by default. To check it, set `PGSSLMODE=verify-full` and
`PGSSLROOTCERT` to the RDS certificate bundle, mounted into the backend container.

## HTTPS

Compose publishes both services on `127.0.0.1` only, so nothing is reachable until a proxy is added.
With two DNS names pointing at the instance, a Caddyfile like this gets certificates by itself:

```
api.example.com {
    reverse_proxy 127.0.0.1:8000
}

review.example.com {
    basic_auth {
        reviewer <hash printed by: caddy hash-password>
    }
    reverse_proxy 127.0.0.1:8501
}
```

**The review screen has only an optional shared password** (`REVIEW_PASSWORD`). Anyone who gets past it
can approve invoices, so never publish it without the `basic_auth` block, and use a long random
password: Caddy does not lock out repeated guesses. If only your own staff need it, do not publish it at all:
open no inbound port for it and forward it to your computer:

```bash
aws ssm start-session --target <instance-id> \
    --document-name AWS-StartPortForwardingSession \
    --parameters '{"portNumber":["8501"],"localPortNumber":["8501"]}'
```

Behind a proxy the upload rate limit sees the proxy's address, so all callers share one limit. To
count each caller, set `FORWARDED_ALLOW_IPS` in `.env` to the address the proxy connects from (the
Docker network's gateway); see [Uvicorn's settings](https://uvicorn.dev/settings/).

## Backups

- Turn on RDS automated backups with a retention of at least 7 days; this allows restoring to a point
  in time.
- Take a manual snapshot before every upgrade.
- Try a restore now and then: restore to a new instance, point `POSTGRES_HOST` at it and check that
  invoices open.
- The secret keeps the `.env` values. Nothing else on the instance needs a backup.

## Estimated monthly cost

On demand, 730 hours, looked up on 27 December 2026.

| Item | Calculation | USD a month | Source |
|---|---|---|---|
| EC2 `t4g.small` | 0.0168 an hour | 12.26 | [listing](https://instances.vantage.sh/aws/ec2/t4g.small) |
| RDS `db.t4g.micro` | 0.016 an hour | 11.68 | [listing](https://instances.vantage.sh/aws/rds/db.t4g.micro) |
| Public IPv4 address | 0.005 an hour | 3.65 | [AWS](https://aws.amazon.com/vpc/pricing/) |
| One secret | 0.40 a month | 0.40 | [AWS](https://aws.amazon.com/secrets-manager/pricing/) |
| 20 GB instance disk (gp3) | 0.0912 a GB | 1.82 | [AWS data file](https://b0.p.awsstatic.com/pricing/2.0/meteredUnitMaps/ec2/USD/current/ebs.json) |
| Total of the above | | **29.81** | |
| Database storage and extra backups | **not priced** | | [AWS](https://aws.amazon.com/rds/postgresql/pricing/) |
| Gemini, per 1,000 invoices | 0.00132 each | 1.32 | measured in `evals/baseline.md` |

Read these as a rough guide, **about 30 USD a month plus database storage**:

- The two instance prices are a third-party listing's lowest figures and are not confirmed for any
  region. Mumbai (`ap-south-1`) is likely to differ.
- The disk price was read by a tool from AWS's data file and not checked on the page itself.
- Data transfer, a domain name and tax are not included.

Check the figures in the [AWS Pricing Calculator](https://calculator.aws/) before deciding.

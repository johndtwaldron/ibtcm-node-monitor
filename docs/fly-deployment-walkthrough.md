# Fly.io deployment walkthrough

Yes, this architecture is completely workable:

```text
GitHub Pages
https://johndtwaldron.github.io/ibtcm-node-monitor/
        │
        │ HTTPS API calls
        ▼
Fly.io Machine
https://ibtcm-demo-jdw.fly.dev
        ├── Python IBTCM API/controller
        ├── private Bitcoin Core regtest node
        ├── GnuCOBOL compiler/runtime
        ├── generated evidence and reports
        └── persistent Fly volume
```

John's Mac would not be involved after deployment.

One important pushback: the current runner should not be exposed publicly quite yet. The signed capability protects against blind cross-site submission, but it is not user authentication. Before switching Pages to Fly, the runner needs server-side rate limits, hard job timeouts, automatic run cleanup and artifact sanitisation.

## What Fly will provide

A Fly Machine can run the Docker image continuously, unlike a serverless function. It can expose the Python API on HTTPS while keeping Bitcoin RPC private. A Fly Volume can retain the regtest blockchain and wallets between restarts. Fly builds and deploys the image using `fly.toml` and `fly deploy`.

- [Fly deployment documentation](https://fly.io/docs/launch/deploy/)
- [Fly configuration reference](https://fly.io/docs/reference/configuration/)
- [Fly volumes documentation](https://fly.io/docs/volumes/overview/)

Because a Fly Volume belongs to one Machine and region, the demonstration should initially run as exactly one Machine in London. That also matches the one-job-at-a-time design.

## Step 1: prepare the repository

These files do not exist yet and should be the next implementation:

```text
Dockerfile
.dockerignore
fly.toml
scripts/fly-entrypoint.sh
.github/workflows/fly.yml
```

The Docker image needs Python 3.11+, GnuCOBOL, Bitcoin Core, the IBTCM source/site/COBOL programs, a non-root runtime user and an entrypoint running:

```bash
python3 -m ibtcm.lab \
  --host 0.0.0.0 \
  --port 8080 \
  --lab-dir /data/lab
```

The Fly Volume would be mounted at `/data`. Bitcoin RPC remains bound inside the Machine; only port `8080` is exposed through Fly's HTTPS proxy.

## Step 2: harden public-demo operation

Before deployment, add:

- Maximum one job globally.
- Per-IP/session cooldown, perhaps one run every 2–5 minutes.
- Maximum runtime, perhaps 60 seconds.
- Maximum artifact size.
- Expiring run directories.
- Automatic regtest reset after a defined number of runs.
- Sanitised errors with no filesystem paths or raw subprocess output.
- A switch such as `IBTCM_PUBLIC_DEMO_ENABLED=true`.
- Optional operator/admin key for unrestricted testing.
- A health endpoint that does not trigger Bitcoin or COBOL work.
- Security headers and structured access logging.

The public user would still only be able to select:

```json
{"scenario_id":"standard-payment"}
```

They could never send commands, JCL, COBOL, RPC methods, wallet addresses or amounts.

## Step 3: install and authenticate Fly

On the Mac:

```bash
brew install flyctl
fly auth signup
```

Or, if an account already exists:

```bash
fly auth login
```

Fly's CLI handles app creation, volumes, deployment, logs and secrets. See the [Fly CLI documentation](https://fly.io/docs/flyctl/).

## Step 4: create the Fly app

From the project directory:

```bash
cd /Users/jdw/workspace/jdwGH/ibtcm-node-monitor

fly launch \
  --no-deploy \
  --name ibtcm-demo-jdw \
  --region lhr \
  --ha=false
```

The name must be globally available, so Fly might require a variation. `--no-deploy` creates/configures the application without exposing unfinished code.

A representative `fly.toml`:

```toml
app = "ibtcm-demo-jdw"
primary_region = "lhr"

[build]
  dockerfile = "Dockerfile"

[env]
  PYTHONPATH = "/app/src"

[http_service]
  internal_port = 8080
  force_https = true
  auto_stop_machines = "off"
  auto_start_machines = true
  min_machines_running = 1

  [http_service.concurrency]
    type = "requests"
    soft_limit = 10
    hard_limit = 20

[[mounts]]
  source = "ibtcm_data"
  destination = "/data"

[[vm]]
  memory = "1gb"
  cpu_kind = "shared"
  cpus = 1

[[http_service.checks]]
  interval = "15s"
  timeout = "3s"
  grace_period = "30s"
  method = "GET"
  path = "/api/v1/health"
```

Memory may need adjustment after measuring Bitcoin Core plus GnuCOBOL compilation.

## Step 5: create persistent storage

```bash
fly volumes create ibtcm_data \
  --app ibtcm-demo-jdw \
  --region lhr \
  --size 1

fly scale count 1 --app ibtcm-demo-jdw
```

One gigabyte should initially be enough for the bounded regtest demonstration, although repeated runs grow the chain.

## Step 6: configure the GitHub Pages origin

The browser origin is `https://johndtwaldron.github.io`, not the full repository path.

```bash
fly secrets set \
  IBTCM_ALLOWED_ORIGINS=https://johndtwaldron.github.io \
  IBTCM_PUBLIC_DEMO_ENABLED=true \
  --app ibtcm-demo-jdw
```

Fly stores secrets encrypted and injects them as environment variables when the Machine starts. Updating secrets causes a restart. See [Fly secrets](https://fly.io/docs/apps/secrets/).

The application should also support a strong environment-backed server secret for signing session capabilities rather than generating a new secret on every restart.

## Step 7: make the first deployment

```bash
fly deploy --app ibtcm-demo-jdw
fly status --app ibtcm-demo-jdw
fly logs --app ibtcm-demo-jdw
```

Test health and the Pages origin:

```bash
curl https://ibtcm-demo-jdw.fly.dev/api/v1/health

curl \
  -H 'Origin: https://johndtwaldron.github.io' \
  https://ibtcm-demo-jdw.fly.dev/api/v1/session
```

The response should include the exact `Access-Control-Allow-Origin`, an expiring capability and the three allowed scenarios. An unrecognised origin should receive `403`.

## Step 8: connect GitHub Pages to Fly

Change `site/config.js` from:

```javascript
window.IBTCM_API_BASE = "";
```

to:

```javascript
window.IBTCM_API_BASE = "https://ibtcm-demo-jdw.fly.dev";
```

After Pages publishes, the browser will:

1. Load the static page from GitHub.
2. Call the Fly session endpoint.
3. Receive the scenario list and short-lived capability.
4. Send an allowlisted job request to Fly.
5. Poll the Fly job endpoint.
6. Animate the real transaction lifecycle.
7. Load real COBOL results and generated reports.
8. Render those facts through the 3270 view.

If Fly is unavailable, the code falls back to the clearly labelled scripted demonstration.

## Step 9: automatic deployment from GitHub

After the first manual deployment works:

```bash
fly tokens create deploy --app ibtcm-demo-jdw
```

Store the app-scoped token as the GitHub Actions secret `FLY_API_TOKEN`. Then `.github/workflows/fly.yml` can deploy backend changes:

```yaml
name: Deploy Fly backend

on:
  push:
    branches: [main]
    paths:
      - "src/**"
      - "mainframe/**"
      - "Dockerfile"
      - "fly.toml"
      - "scripts/fly-entrypoint.sh"
      - ".github/workflows/fly.yml"

jobs:
  deploy:
    runs-on: ubuntu-latest
    concurrency: fly-production
    steps:
      - uses: actions/checkout@v4
      - uses: superfly/flyctl-actions/setup-flyctl@master
      - run: flyctl deploy --remote-only
        env:
          FLY_API_TOKEN: ${{ secrets.FLY_API_TOKEN }}
```

Fly recommends an app-specific deploy token in GitHub Actions rather than a broader account token. See the [Fly GitHub Actions guide](https://fly.io/docs/launch/continuous-deployment-with-github-actions/).

## What “full suite” initially means

The hosted version can genuinely run Bitcoin Core regtest, real transactions and confirmations, deterministic Python validation, GnuCOBOL, fixed-width records, return codes, treasury reports, the secured REST API, the modern dashboard and the 3270 display.

It would not initially run real IBM MQ. It would emit the same MQ-compatible event contract through the hosted adapter. Real IBM MQ remains a local demonstration until there is a properly licensed hosted MQ service.

## Recommended next move

1. Add rate limits, timeouts and cleanup.
2. Add environment-backed session signing.
3. Build and test the Docker image locally.
4. Add `fly.toml` without deploying.
5. Review the resulting files together.
6. Create the Fly account/app.
7. Deploy manually.
8. Connect Pages only after direct API testing passes.

This provides a controlled route from “works on John's Mac” to “an interviewer can press Run and watch a real Bitcoin/COBOL job happen.”

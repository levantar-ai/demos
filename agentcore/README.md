# AgentCore demo series

Demos accompanying the blog series on Amazon Bedrock AgentCore. Each post has
its own directory here, and **every demo is fully standalone**: clone the repo,
`cd` into one directory, and deploy it without touching any other demo. Later
posts copy the previous demo forward and add their delta, so the blog post is
the diff between the two directories. Everything carried forward stays working,
it just is not re-explained, the post it belongs to covers it.

## The system

The series builds one thing, the order support agent for Brightwell, a small
online retailer of outdoor kit that ships with DPD and Royal Mail. Posts 01
to 04 put the primitives in place, a runtime, a tool that looks orders up,
memory and a sandbox, each as a plain Python handler with no model in it.
Post 05 makes the agent know who it is acting for. A later post puts a
model in the loop and hands it those primitives, which
is where they start working together, and the posts after that make the one
agent fit for production.

The orders behind it are generated, three hundred across forty customers,
by `scripts/make_orders.py`, so every demo from 04 on works against the
same data and the same customer ids.

## Series

| # | Demo | Post | What it adds |
|---|------|------|--------------|
| 01 | [`01-first-agent/`](01-first-agent/) | [read →](01-first-agent/POST.md) | A minimal agent deployed to AgentCore Runtime |
| 02 | [`02-gateway/`](02-gateway/) | [read →](02-gateway/POST.md) | Tools via AgentCore Gateway, authenticated with Cognito |
| 03 | [`03-memory/`](03-memory/) | [read →](03-memory/POST.md) | Short- and long-term memory |
| 04 | [`04-builtin-tools/`](04-builtin-tools/) | [read →](04-builtin-tools/POST.md) | Code Interpreter sandbox |
| 05 | [`05-identity/`](05-identity/) | [read →](05-identity/POST.md) | Who is calling, and the agent's own credentials in the token vault |
| 06 | [`06-model-in-the-loop/`](06-model-in-the-loop/) | [read →](06-model-in-the-loop/POST.md) | A model given the tools, choosing how to answer |
| 07 | [`07-observability/`](07-observability/) | [read →](07-observability/POST.md) | Tracing an agent, one turn at a time |
| 08 | [`08-runtime-app/`](08-runtime-app/) | [read →](08-runtime-app/POST.md) | The SDK's `BedrockAgentCoreApp` in place of the hand-written server |
| 09 | [`09-evals/`](09-evals/) | [read →](09-evals/POST.md) | AgentCore Evaluations as a quality gate, and on live sessions |
| 10 | `10-multi-agent/` *(planned)* | | Supervisor/worker topologies |
| 11 | `11-cost/` *(planned)* | | Cost modelling |
| 12 | `12-case-study/` *(planned)* | | The finished system |

## Conventions (namespacing)

All demos share one AWS account and must coexist:

- **AWS resources:** `demos-agentcore-<demo>-…` (runtime names use `_` per
  AgentCore constraints, e.g. `demos_agentcore_01_first_agent`)
- **ECR repositories:** `demos/agentcore/<demo>`
- **Terraform state keys:** `terraform/demos/agentcore/<demo>/terraform.tfstate`
- **Log groups:** `/aws/bedrock-agentcore/…` (created by the service)
- **Region:** `us-east-1` (AgentCore); state bucket lives in `eu-west-2`

## CI vs deployment

CI (**verification only**) runs tests, quality and security gates for every
demo, terraform validate + tflint + Trivy (misconfig/secrets), ruff + pytest
(or go vet/test) for agent code, and an arm64 container build check. Changed
demos are verified on PRs; all demos on `main`.

Deployment is **out-of-band**, always run locally:

```bash
make demo-init  DEMO=agentcore/01-first-agent
make demo-image DEMO=agentcore/01-first-agent
make demo-plan  DEMO=agentcore/01-first-agent
make demo-apply DEMO=agentcore/01-first-agent
make demo-destroy DEMO=agentcore/01-first-agent
```

`demo-image` creates the ECR repository, builds the agent as `linux/arm64` and
pushes it tagged with the short git SHA. It comes before `demo-apply` because
the runtime cannot be created until the image it references exists. It needs
Docker with `buildx` able to produce arm64, which on an x86 host means QEMU
binfmt is registered.

Tags are immutable, so building from a dirty tree tags different content with
HEAD's SHA and the push is refused. Commit first. To redeploy an image that
already exists, name it and skip the build:

```bash
make demo-apply DEMO=agentcore/01-first-agent IMAGE_TAG=cumulative-5abdb9b
```

## Structure of a demo

```
agentcore/<nn-name>/
├── agent/          # container the runtime executes (Dockerfile + code)
├── terraform/      # standalone stack, ECR, IAM and AgentCore resources
└── README.md       # what the post demonstrates, how to run it
```

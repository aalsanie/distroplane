# Architecture

Distroplane turns prebuilt artifacts and a JSON configuration into an immutable plan. Separate provider processes publish to each destination. The saved plan and journal let the CLI recover an interrupted release.

```mermaid
flowchart LR
  A[Artifacts and configuration] --> B[Planner]
  B --> C[Immutable plan]
  C --> D[Executor]
  D --> E[Provider processes]
  E --> F[Destinations]
  D --> G[Append-only journal]
  C --> H[Reducer]
  G --> H
  H --> I[Status and evidence]
  H -->|unfinished work| D
```

## Plan and execute

The planner verifies artifact sizes and SHA-256 digests, provider identities and executables, required capabilities, and dependencies. The plan ID hashes semantic intent. Local artifact source paths are excluded from that hash, while paths inside provider configuration and action payloads contribute to it. Saved plans retain absolute paths for execution.

The executor schedules ready operations with leases, bounded attempts and timeouts. Each side effect has a stable idempotency key. Before releasing the request to a provider, the host persists its dispatch in a checksummed, writer-locked journal. Recovery replays that journal against the original plan and reconciles uncertain outcomes. An incomplete final frame can be repaired; complete corruption stops execution. An interrupted reconciliation closes its observation on lease release or expiry, without changing the outstanding outcome or evidence. A new lease permits observation of the same attempt, not another dispatch. The host does not guarantee exactly-once delivery. [Original-run recovery](cli.md#check-and-resume).

## Provider boundary

The official configuration frontend translates schema-2 options to opaque target configuration. Schema 1 accepts custom providers directly. The kernel validates the envelope, credential references and collisions. Each subprocess gets one size- and time-bounded JSON exchange and only its approved environment.

| Request | Provider responsibility |
| --- | --- |
| `describe` | Report identity, protocol versions, and capabilities |
| `plan` | Validate the destination and return proposed operations without publication |
| `apply` | Execute a planned operation using its idempotency key |
| `reconcile` | Observe an existing submission |

Evidence exports recorded operation states, artifact and provider identities, external references, and the journal digest. Each provider documents what its destination observations prove. [Wire examples](../protocol/examples/v1/messages.json) · [Compatibility](compatibility.md) · [Provider configuration](configuration.md).

## Write a provider

Start with the [standalone Python provider](../protocol/conformance/external_provider.py). From the repository root, send it a real protocol request:

```sh
printf '%s\n' '{"protocolVersion":"1","requestId":"hello","operation":"describe","payload":{}}' | python3 protocol/conformance/external_provider.py
```

The response echoes `hello` and lists the provider's identity and capabilities. Implement the four operations above in an executable. Return one JSON response on stdout, write diagnostics on stderr, and keep credential values out of both. In a schema-1 target, set `provider.name` to the advertised name and `provider.executable` to the executable path. [Conformance cases](../protocol/conformance/test_conformance.py).

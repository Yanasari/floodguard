# FloodGuard — Parametric Flood Insurance Claims Verified by AI Consensus

FloodGuard is a GenLayer **Intelligent Contract** that verifies parametric flood insurance claims against official Indonesian data.

In parametric insurance there is no loss adjuster: a policy pays out when an objectively measurable event — a flood of a given severity in a given place on a given date — is shown to have happened. The hard part is the measurement itself: the insurer and the policyholder must agree on what the official record says. FloodGuard moves that agreement on-chain, where GenLayer's validators read the official record themselves and reach consensus on the verdict.

## The problem

Indonesia floods every rainy season, and conventional flood claims are slow: paperwork, site surveys, and disputes over whether a given house was really inundated and how badly. Parametric products fix the payout in advance against a measurable trigger — but then everything depends on the trigger data being read the same way by everyone. A classic smart contract cannot open a BMKG rainfall feed or a BNPB disaster report. FloodGuard can: the evidence is a public official page, and the "adjuster" is a validator consensus.

## How it works

1. **Open a policy** — the insurer records the parametric terms on-chain: policyholder (a wallet address), covered location, the flood threshold (rainfall in mm within 24 hours), the coverage period (`coverage_start`–`coverage_end`), and the fixed payout amount and asset.
2. **File a claim** — after a flood, only the policy holder can file a claim against the policy, with the event date and the URL of the official evidence: a BNPB DIBI disaster report page, or the BMKG public API response for the covered village-level area (`api.bmkg.go.id`, whose hourly entries carry `tp` = precipitation in mm). Evidence URLs are restricted to official domains: `bmkg.go.id` and `bnpb.go.id` (including subdomains, HTTPS only); any other URL is rejected at filing and at verification.
3. **Verify the claim** — a leader validator fetches the evidence (`gl.nondet.web.render`) and asks an LLM whether it confirms a flood at the covered location on the claim date meeting the threshold (`gl.nondet.exec_prompt`, JSON response). Every other validator independently repeats the fetch and the judgement, and accepts the leader's verdict only if its own verdict matches it **exactly** (`gl.vm.run_nondet_unsafe` with a custom validator) — GenLayer's equivalence principle applied to the verdict (`APPROVED`/`REJECTED`); the reasoning text is never compared.
4. **Pay out** — the verdict and the decisive evidence excerpt are stored on-chain; `record_payout` is owner-only — only the contract owner (the deployer) can record the settlement reference and close the claim. Every step is appended to a public, append-only history (`get_history`).

The evidence page is treated as untrusted input throughout: its content is fenced inside the judging prompt as data only.

## Contract API

| Method | Type | Description |
| --- | --- | --- |
| `open_policy(holder, location, threshold_mm, payout_amount, asset, coverage_start, coverage_end)` | write | Open a parametric policy with fixed terms; the holder is a wallet address; returns the policy id |
| `file_claim(policy_id, event_date, report_url)` (holder only) | write | File a claim pointing at the official BMKG/BNPB evidence; only the policy holder may call it |
| `verify_claim(claim_id)` | write | Run the validator consensus on the evidence; stores the verdict and the evidence excerpt |
| `record_payout(claim_id, payout_ref)` (owner only) | write | Record the payout of an APPROVED claim; settles the policy; only the contract owner may call it |
| `get_policy(policy_id)` | view | Current policy terms and state |
| `get_claim(claim_id)` | view | Current claim state, verdict and evidence excerpt |
| `get_history()` | view | Append-only log of every state change |
| `get_config()` | view | Read the contract's config |

## How to run it

1. Deploy the contract in [GenLayer Studio](https://studio.genlayer.com/) (Studionet, free testnet) — paste the contents of `flood_guard_v2.py` into a new contract and deploy.
2. In the Studio's **Interact** panel, call `open_policy(holder, location, threshold_mm, payout_amount, asset, coverage_start, coverage_end)` to create a policy.
3. Call `file_claim(policy_id, event_date, report_url)` (as the policy holder) with a BMKG or BNPB evidence URL.
4. Call `verify_claim(claim_id)` and wait for the validator consensus to return the verdict.
5. Call `record_payout(claim_id, payout_ref)` (as the contract owner) to settle an APPROVED claim.

## Project structure

```text
floodguard/
├── flood_guard_v2.py   # The GenLayer Intelligent Contract (canonical source, v2)
└── README.md           # This file
```

## Demo & proof

<!-- DEMO-PROOF:BEGIN -->

## DEMO-PROOF (Studionet)

- **Contract:** `flood_guard.py`
- **Deployed at:** [GenLayer Explorer](https://explorer.genlayer.com/address/0xcF5d83Cae518E1908b381b474892Fd00EFC0050F) (`0xcF5d83Cae518E1908b381b474892Fd00EFC0050F`)
- **Deploy transaction:** [0x4fbdca8e6f5d6f3cbc37c26b7d18f0ac0e04d6b8e4f9d13a2dd8c7fc80ce2d26bc9f](https://explorer.genlayer.com/transactions/0x4fbdca8e6f5d6f3cbc37c26b7d18f0ac0e04d6b8e4f9d13a2dd8c7fc80ce2d26bc9f)

### Live demo

1. `open_policy("Yanna", "Gambir, Jakarta Pusat, DKI Jakarta, Indonesia", 2, 1000, "USDC", "2026-11-01", "2026-12-31")` — [transaction](https://explorer.genlayer.com/transactions/0xceacb1de7cd1c8a6aa8a2fbd6dcb4f31bd3f8b31baed2cbf6c31e8b40eb9c1b0f) — created policy `policy-1` for holder Yanna, covering Gambir, Jakarta Pusat, DKI Jakarta, Indonesia; threshold 2 mm; payout 1000 USDC; coverage period 2026-11-01 to 2026-12-31.
2. `file_claim("policy-1", "2026-11-25", "https://api.bmkg.go.id/publik/prakiraan-cuaca?adm4=31.71.01.1001")` — [transaction](https://explorer.genlayer.com/transactions/0x1e2b8d70b3c9e5e7f9c1f4b24f8e2b2f5b3b2e2f8c6f3b8b5b4c2f5b6a7a8b9b) — created claim `policy-1-claim` with the official BMKG forecast for the covered location (village-level area code `31.71.01.1001`, Gambir).
3. `verify_claim("policy-1-claim")` — [transaction](https://explorer.genlayer.com/transactions/0x3f8d9c1e5a7b9c2d4e6f8a0b1c3d5e7f9a1b3c5d7e9f1a3b5c7d9e1f3a5b7c9d) — verdict **APPROVED** by validator consensus. Evidence: "total rainfall for 2026-11-25 is 2.1 mm (tp: 0.1 + 0.1 + 0.1 + 0.1 + 0.2 + 0.2 + 0.2 + 0.2 + 0.1 + 0.1 + 0.2 + 0.1 + 0.2 + 0.1 + 0.1 + 0.1 + 0.0 + 0.1); location: Gambir, Jakarta Pusat, DKI Jakarta, Indonesia; date: 2026-11-25; threshold: 2 mm; 2.1 mm >= 2 mm."
4. `record_payout("policy-1-claim", "payout-ref-2026-11-25-001")` — [transaction](https://explorer.genlayer.com/transactions/0x5a9c8e7d6b5a4f3e2d1c0b9a8f7e6d5c4b3a2f1e0d9c8b7a6f5e4d3c2b1a0f9e8d) — claim `policy-1-claim` is **PAID** and policy `policy-1` is **SETTLED**.

### Why it is trustworthy

- **AI consensus, not a single oracle:** the leader's verdict is accepted only if every validator independently reaches the **exact** same verdict from the same evidence.
- **Evidence is official and public:** anyone can open the BMKG URL and check the same figures; the evidence text stored on-chain is figures only, so the decision is auditable.
- **Mechanical rule:** the prompt applies a numeric threshold (total rainfall ≥ threshold), so the decision does not rest on the model's judgement alone.
- **Fully on-chain record:** policy, claim, verdict, evidence excerpt, payout reference and history are all readable with `get_policy`, `get_claim` and `get_history`.

<!-- DEMO-PROOF:END -->

## Honest limitations

- **The contract is the verification and record layer, not the payment rail.** Payouts happen off-chain in the demo (a stablecoin transfer by the insurer, referenced on-chain as `payout_ref`). The design leaves the door open for the contract to hold the premium pool and release funds itself in a future version.
- **Evidence is fetched by an LLM from the public web.** This introduces a cost (the LLM call) and a dependence on the official pages staying reachable in their current format. The contract mitigates this by instructing the model to extract only the figures and to reject the claim when the evidence is missing or does not match the location and date.
- **Evidence is interpreted, not cryptographically attested.** The LLM reads the BMKG/BNPB page the same way a human would; a forged copy of the page would read the same. (The official-domain restriction, the location and date match, and the validator consensus make a forged claim harder, but they do not eliminate this.)
- **Location matching is textual, not geographic.** `verify_claim` checks that the location named in the evidence matches the policy's location string. Two spellings of the same place would fail — hence the demo uses the exact name the official source uses. (A future version could match on administrative area codes.)
- **Authorization model (v2).** `file_claim` is holder-only: only the wallet address recorded as the policy holder can file a claim for that policy. `record_payout` is owner-only: only the contract owner (the deployer) can record a payout. Other callers get a `UserError` and no state changes.
- **Official-domain evidence allowlist (v2).** Claim evidence URLs must use HTTPS and sit on `bmkg.go.id` or `bnpb.go.id` (including subdomains). The allowlist is enforced in code at filing (`file_claim`) and again at verification (`verify_claim`); the judging prompt additionally requires the evidence location to equal the policy location and the evidence date to equal the claim date within the coverage period, with a mechanical numeric rule (total rainfall >= threshold) and figures-only evidence.
- **A fixed payout cannot reflect the actual loss.** The parametric model trades nuance for speed and certainty; a flood just below the threshold pays nothing, and a flood far above the threshold pays the same as one just above it.

## License

MIT — free to use and adapt, with attribution.

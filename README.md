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

- **Contract:** `flood_guard_v2.py` (the only canonical source; the superseded v1 `flood_guard.py` was removed from the repo)
- **Deployed at:** [GenLayer Explorer](https://explorer-studio.genlayer.com/address/0x438E643A0bAbDDe90aE61c6D1707529faC373f27) (`0x438E643A0bAbDDe90aE61c6D1707529faC373f27`)
- **Deploy transaction:** [0x5ea292f9bdc8a67f32e360ed0e794e36c6237c013b0ca5d920889f9d74281fb7](https://explorer-studio.genlayer.com/transactions/0x5ea292f9bdc8a67f32e360ed0e794e36c6237c013b0ca5d920889f9d74281fb7)
- **Deployer (contract owner):** `0x0d1e8B737614bCb563A4BaB329bC257D200B42B4` (verified on the explorer as the contract creator)

Demo parameters: the v1 demo used event date 2026-11-25, but the BMKG feed is a 3-day forecast and no longer covers that date, so the demo event date is 2026-12-09 (3.3 mm total rainfall, above the 2 mm threshold) with coverage 2026-12-01 to 2026-12-31; 2026-11-25 is reused as the out-of-coverage date in the negative tests. The holder is stored in its checksummed form (`0x0d1e8B737614bCb563A4BaB329bC257D200B42B4`): the contract compares the holder with the sender address as a case-sensitive string and the chain reports the sender checksummed, so a policy opened with the lowercase form of the address cannot be claimed by its holder (see the negative tests).

### Live demo

1. `open_policy("0x0d1e8B737614bCb563A4BaB329bC257D200B42B4", "Gambir, Jakarta Pusat, DKI Jakarta, Indonesia", 2, 1000, "USDC", "2026-12-01", "2026-12-31")` — [transaction](https://explorer-studio.genlayer.com/transactions/0x3e64727f7b227e6af6030aa46646b0beed9d4539abde7afc59d3d95f7e94909b) — created policy `policy-3` for the holder wallet, covering Gambir, Jakarta Pusat, DKI Jakarta, Indonesia; threshold 2 mm; payout 1000 USDC; coverage period 2026-12-01 to 2026-12-31. (Policies `policy-1` — holder in lowercase form — and `policy-2` — holder `0x2D0A96FE7629BD41a4787468c1A3bA6cD9a2B000` — were opened first for the authorization tests; see below.)
2. `file_claim("policy-3", "2026-12-09", "https://api.bmkg.go.id/publik/prakiraan-cuaca?adm4=31.71.01.1001")` — [transaction](https://explorer-studio.genlayer.com/transactions/0xd2345981145df17d5ff51d1bae006d97f4d17e9c84437ba1fb16307f572e5c9f) — created claim `policy-3-claim` with the official BMKG forecast for the covered location (village-level area code `31.71.01.1001`, Gambir).
3. `verify_claim("policy-3-claim")` — [transaction](https://explorer-studio.genlayer.com/transactions/0x500a2c860912c224b048036791ab71b0511711cb5da38cd86dad36d6eb0b92e9) — verdict **APPROVED** by validator consensus. Evidence: "Rainfall 2026-12-09: 0 + 0.1 + 1.2 + 0.3 + 1.7 = 3.3 mm, threshold 2 mm".
4. `record_payout("policy-3-claim", "payout-ref-2026-12-09-001")` — [transaction](https://explorer-studio.genlayer.com/transactions/0x680c452ec87b09f6ea58bf141b9530ed2eaf92b23d88d48eed538663bf1aadb5) — claim `policy-3-claim` is **PAID** and policy `policy-3` is **SETTLED**.

### Negative tests (same deployment)

- **Unauthorized file_claim:** `file_claim("policy-2", "2026-12-09", <BMKG URL>)` from the deployer wallet (not the policy holder) — [transaction](https://explorer-studio.genlayer.com/transactions/0x1d2b7319192dbf67741bec04efe2dfd734bda6ee6abbd19666af990d232756e7) — rejected with "[rollback] Only the policy holder can file a claim for this policy"; no claim was created (`get_claim("policy-2-claim")` errors).
- **Non-official evidence URL:** `file_claim("policy-3", "2026-12-09", "https://example.com/flood-report")` — [transaction](https://explorer-studio.genlayer.com/transactions/0x7f3e9f73b1446cd1bd23c08475578ccc5e2a58ab3060766f697b1a65edc59f60) — rejected with "[rollback] Evidence URL must be an official BMKG/BNPB page (host bmkg.go.id or bnpb.go.id, https)"; the claim slot stayed free. (An earlier attempt on `policy-1` — [transaction](https://explorer-studio.genlayer.com/transactions/0x4a4810e3ef4111af35096a6e523df0cb9662e30cdbfaadd42e330c816d47f5bc) — was rejected at the holder check instead, because `policy-1` was opened with the lowercase holder address while the chain reports the sender checksummed; the holder comparison is case-sensitive.)
- **Wrong date:** `file_claim("policy-3", "2026-11-25", <BMKG URL>)` — [transaction](https://explorer-studio.genlayer.com/transactions/0xa1e2e8110a5c1b5d8a57d4828a6e536d7c4941b075dde6d240358d12b926726f) — rejected with "[rollback] Event date 2026-11-25 is outside the coverage period 2026-12-01..2026-12-31".
- **Unauthorized record_payout:** `record_payout("policy-3-claim", "payout-ref-unauthorized-test")` from a non-owner account (`0x8590e584E02D17D22B58D2f54f6E13f8089934eb`; the burner `0x2D0A96FE7629BD41a4787468c1A3bA6cD9a2B000` was not among the connected accounts) while the claim was APPROVED — [transaction](https://explorer-studio.genlayer.com/transactions/0xee873d29c58f76f2fc65a013f4c9e9819f7fa4002ccfc47a4b05243d0f5bc349) — rejected with "[rollback] Only the contract owner can record a payout"; the claim stayed APPROVED.
- **Wrong location:** `open_policy` for `policy-4` covering "Bogor, Jawa Barat, Indonesia" — [transaction](https://explorer-studio.genlayer.com/transactions/0x5155765e99c85cdb339b242d520928668a35f89ce434f1f3b3a38e42f7ff4b69) — then `file_claim("policy-4", "2026-12-09", <BMKG Gambir URL>)` — [transaction](https://explorer-studio.genlayer.com/transactions/0x8521a67bf32b97cd250b8def195940f0b5b49dc4f6ff0451fee104f432a71d66) — and `verify_claim("policy-4-claim")` — [transaction](https://explorer-studio.genlayer.com/transactions/0x77f841da87bce3adab04bc216c04ebaf017fe8659eefa0ed06833289c41aebc1) — verdict **REJECTED**: "Location: Gambir, Jakarta Pusat, DKI Jakarta (not Bogor). Rainfall 2026-12-09 (UTC): 1.2 + 0.3 + 1.7 = 3.2 mm (data truncated), threshold 2 mm. Location test fails."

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

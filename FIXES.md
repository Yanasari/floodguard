# FloodGuard — Steward fixes (resubmission, Dec 7, 2026)

This note documents the corrections made for the resubmission of FloodGuard (submission `4bfb52d5-0d99-4b5b-be4e-5c9dc9e9fe60`), after the steward review of Dec 4, 2026. The canonical contract source is `flood_guard_v2.py` (the only contract file in this repo; v1 `flood_guard.py` was removed). The deployed contract was created verbatim from the committed file; its `gen_getContractCode` output can be diffed against the commit.

## 1. Matching source and deployment

The v1 deployment used an older, looser adjudication prompt than the GitHub source. The v2 contract (`flood_guard_v2.py`) was deployed verbatim from the committed file:

- Contract: `0x438E643A0bAbDDe90aE61c6D1707529faC373f27` (Studionet)
- Deploy transaction: `0x5ea292f9bdc8a67f32e360ed0e794e36c6237c013b0ca5d920889f9d74281fb7`
- Deployer (owner): `0x0d1e8B737614bCb563A4BaB329bC257D200B42B4` (verified as the creator on the explorer)

## 2. Authorized actors

- `file_claim` is holder-only: only the wallet address recorded as the policy holder can file a claim for that policy. Other callers get a `UserError` and no state changes.
- `record_payout` is owner-only: only the contract owner (the deployer) can record a payout. Other callers get a `UserError` and no state changes.

## 3. Evidence authentication

Claim evidence URLs must use HTTPS and sit on official domains (`bmkg.go.id` / `bnpb.go.id`, including subdomains), enforced in code at filing (`file_claim`) and again at verification (`verify_claim`). The adjudication prompt additionally requires the evidence location to equal the policy location and the evidence date to equal the claim date within the coverage period, with a mechanical numeric rule (total rainfall >= threshold) and figures-only evidence.

## Redeploy tests (Dec 7, 2026, contract `0x438E...3f27`)

Demo policy `policy-3` (holder `0x0d1e8B737614bCb563A4BaB329bC257D200B42B4`, Gambir, Jakarta Pusat, DKI Jakarta, Indonesia; threshold 2 mm; payout 1000 USDC; coverage 2026-12-01 to 2026-12-31):

- Happy path: `file_claim("policy-3", "2026-12-09", <BMKG URL>)` (`0xd2345981145df17d5ff51d1bae006d97f4d17e9c84437ba1fb16307f572e5c9f`), `verify_claim("policy-3-claim")` (`0x500a2c860912c224b048036791ab71b0511711cb5da38cd86dad36d6eb0b92e9`) → **APPROVED**, evidence "Rainfall 2026-12-09: 0 + 0.1 + 1.2 + 0.3 + 1.7 = 3.3 mm, threshold 2 mm"; `record_payout("policy-3-claim", "payout-ref-2026-12-09-001")` (`0x680c452ec87b09f6ea58bf141b9530ed2eaf92b23d88d48eed538663bf1aadb5`) → **PAID**, policy **SETTLED**.
- Unauthorized `file_claim` on `policy-2` (holder `0x2D0A96FE7629BD41a4787468c1A3bA6cD9a2B000`) from the deployer wallet: rejected — `0x1d2b7319192dbf67741bec04efe2dfd734bda6ee6abbd19666af990d232756e7` ("Only the policy holder can file a claim for this policy"), no claim created.
- Non-official URL (`https://example.com/flood-report`) on `policy-3`: rejected — `0x7f3e9f73b1446cd1bd23c08475578ccc5e2a58ab3060766f697b1a65edc59f60` ("Evidence URL must be an official BMKG/BNPB page (host bmkg.go.id or bnpb.go.id, https)"), claim slot stayed free.
- Wrong date (`2026-11-25`, outside coverage) on `policy-3`: rejected — `0xa1e2e8110a5c1b5d8a57d4828a6e536d7c4941b075dde6d240358d12b926726f` ("Event date 2026-11-25 is outside the coverage period 2026-12-01..2026-12-31").
- Unauthorized `record_payout` on the APPROVED claim from a non-owner account (`0x8590e584E02D17D22B58D2f54f6E13f8089934eb`): rejected — `0xee873d29c58f76f2fc65a013f4c9e9819f7fa4002ccfc47a4b05243d0f5bc349` ("Only the contract owner can record a payout"), claim stayed APPROVED.
- Wrong location: `policy-4` covering "Bogor, Jawa Barat, Indonesia" with the same BMKG Gambir URL — `verify_claim("policy-4-claim")` (`0x77f841da87bce3adab04bc216c04ebaf017fe8659eefa0ed06833289c41aebc1`) → **REJECTED** ("Location: Gambir, Jakarta Pusat, DKI Jakarta (not Bogor). Rainfall 2026-12-09 (UTC): 1.2 + 0.3 + 1.7 = 3.2 mm (data truncated), threshold 2 mm. Location test fails.").

## Notes on the demo parameters

- The v1 demo used event date 2026-11-25, but the BMKG feed is a 3-day forecast and no longer covers that date, so the demo event date is 2026-12-09; 2026-11-25 is reused as the out-of-coverage date in the negative tests.
- The holder address is stored in its checksummed form. The contract compares the holder with the sender address as a case-sensitive string, and the chain reports the sender checksummed; a policy opened with the lowercase form of the holder address cannot be claimed by its holder (observed on `policy-1`: the first non-official-URL attempt, `0x4a4810e3ef4111af35096a6e523df0cb9662e30cdbfaadd42e330c816d47f5bc`, was rejected at the holder check for this reason). The demo therefore uses `policy-3`, whose holder is stored checksummed. A future revision could compare addresses case-insensitively.

## 4. Evidence URL userinfo bypass (steward rejection, Dec 13, 2026)

The Dec 7 evidence check parsed the host by cutting at the first `:`,
so `https://bmkg.go.id:443@attacker.example/report` passed the
official-domain check even though its actual hostname is
`attacker.example`. Both `file_claim` and `verify_claim` reused that
check.

Corrected in `flood_guard_v2.py`: `_evidence_host` now parses the
actual HTTPS authority strictly and rejects user information outright
(any `@` in the authority), so an official name before `@` cannot
authorize a different host. Ports must be numeric and in range, and
the host must be a plain DNS name. The same helper guards filing and
verification. Regression tests: `python3 test_url_validation.py`
(covers the steward's exact URL, the `bnpb.go.id` variant, lookalike
hosts, and legitimate official/subdomain/port URLs).

Corrected deployment (Dec 14, 2026):

- Contract: `0xbDB81CFE8386ca3729517b362DADe16A7Ec72edd` (Studionet)
- Deploy transaction: `0xee4c0be8c5279c6f62c56aefbaae2cfbe1334cb1546982d209c86f96b8921c13`
- Deployer (owner): `0x0d1e8B737614bCb563A4BaB329bC257D200B42B4`
- `gen_getContractCode` output diffed against the committed
  `flood_guard_v2.py`: identical (verbatim).
- On-chain negative test (Dec 14, 2026): `open_policy` tx
  `0xff94c47ec50e6f2002f3ca1639ef8b0981d6c2a57c04c5cf746bb82cc8340953`
  created `policy-1`; `file_claim` with
  `https://bmkg.go.id:443@attacker.example/report` was rejected
  (tx `0x1ef44a1cdcf717b10a75c24068137a004fc703b217e9a6834eb209a8300a98cf`,
  "Evidence URL must be an official BMKG/BNPB page") and the policy
  stayed `ACTIVE` with its claim slot free.

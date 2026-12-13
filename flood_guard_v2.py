# v0.2.16
# { "Depends": "py-genlayer:1jb45aa8ynh2a9c9xn3b7qqh8sm5q93hwfp7jqmwsfhh8jpz09h6" }

import json

from genlayer import *


class FloodGuard(gl.Contract):
    """
    FloodGuard - Parametric flood insurance claims verified by AI consensus.

    Parametric insurance removes the loss adjuster from the loop: a policy
    pays out when an objectively measurable event (a flood of a given
    severity in a given place on a given date) is shown to have happened.
    The trust problem is the measurement itself - the insurer and the
    policyholder must agree on what the official record says.

    FloodGuard moves that agreement on-chain as a GenLayer Intelligent
    Contract:

    - A policy is opened with fixed parametric terms: the covered location,
      the coverage period, the flood threshold (rainfall in mm within 24h
      as reported by the Indonesian Meteorological Agency, BMKG, or an
      official BNPB disaster report), and the fixed payout amount. The
      policy's "holder" field is the holder's wallet address.
    - When a flood is believed to have occurred, the policy holder - and
      only the holder - files a claim pointing at the public official
      report page (BMKG / BNPB) as evidence. Evidence URLs are accepted
      only on the official bmkg.go.id / bnpb.go.id domains, and the claim
      date must fall inside the policy's coverage period.
    - verify_claim() lets a leader validator fetch the report page and
      asks an LLM to extract the report's location, its event date, and
      its rainfall figures, and to apply a mechanical numeric rule: the
      claim is APPROVED only if the extracted location matches the
      policy location, the extracted date equals the claim date (inside
      the coverage period), and the rainfall total meets the threshold.
      The other validators repeat the fetch and the judgement
      independently and accept the leader's verdict only if their own
      verdict matches it exactly (GenLayer's equivalence principle
      applied to the verdict - the evidence figures are never compared
      as free text beyond the verdict check).
    - The verdict (APPROVED / REJECTED) and the decisive figures are
      stored on-chain; record_payout() - callable only by the contract
      owner - then closes an approved claim with a payout reference.

    This file is the single canonical source: the deployed contract is
    this file verbatim, so the GitHub source and the on-chain deployment
    cannot drift apart.

    Honest scope of this version: FloodGuard is the verification and record
    layer. It does not custody premiums or payouts; settlement happens
    off-chain against the immutable on-chain verdict.
    """

    owner: Address
    claim_count: u256
    claims: TreeMap[str, str]
    history: DynArray[str]

    # Official evidence domains (hosts equal to, or subdomains of, these).
    OFFICIAL_EVIDENCE_DOMAINS = ("bmkg.go.id", "bnpb.go.id")

    def __init__(self) -> None:
        self.owner = gl.message.sender_address
        self.claim_count = u256(0)

    # ---------- helpers ----------

    def _load_claim(self, claim_id: str) -> dict:
        raw = self.claims.get(claim_id, "")
        if raw == "":
            raise gl.vm.UserError(f"Unknown claim: {claim_id}")
        return json.loads(raw)

    def _save_claim(self, claim_id: str, claim: dict) -> None:
        self.claims[claim_id] = json.dumps(claim)

    def _log(self, entry: dict) -> None:
        self.history.append(json.dumps(entry))

    def _sender(self) -> str:
        return str(gl.message.sender_address)

    def _evidence_host(self, url: str) -> str:
        # Parse the authority (host[:port]) of an https URL strictly.
        # User information ("https://bmkg.go.id:443@evil.example/") is
        # rejected outright: the text before "@" is not the host, and
        # accepting it would let an official name authorize a different
        # host. Returns "" for anything that is not a plain DNS host
        # with an optional numeric port.
        if not url.lower().startswith("https://"):
            return ""
        if any(ord(c) <= 32 or c == "\\" for c in url):
            return ""
        authority = url[len("https://"):]
        for delimiter in "/?#":
            authority = authority.split(delimiter, 1)[0]
        if authority == "" or "@" in authority:
            return ""
        host = authority
        if ":" in authority:
            host, _, port = authority.rpartition(":")
            if not port.isdigit() or not (1 <= int(port) <= 65535):
                return ""
        host = host.lower()
        if host.endswith("."):
            host = host[:-1]
        if host == "" or len(host) > 253:
            return ""
        for label in host.split("."):
            if (
                label == ""
                or len(label) > 63
                or label.startswith("-")
                or label.endswith("-")
                or not all(c.isascii() and (c.isalnum() or c == "-") for c in label)
            ):
                return ""
        return host

    def _is_official_evidence_url(self, url: str) -> bool:
        host = self._evidence_host(url)
        if host == "":
            return False
        for domain in self.OFFICIAL_EVIDENCE_DOMAINS:
            if host == domain or host.endswith("." + domain):
                return True
        return False

    def _require_official_evidence(self, report_url: str) -> None:
        if not self._is_official_evidence_url(report_url):
            raise gl.vm.UserError(
                "Evidence URL must be an official BMKG/BNPB page "
                "(host bmkg.go.id or bnpb.go.id, https)"
            )

    # ---------- writes ----------

    @gl.public.write
    def open_policy(
        self,
        holder: str,
        location: str,
        threshold_mm: u256,
        payout_amount: u256,
        asset: str,
        coverage_start: str,
        coverage_end: str,
    ) -> str:
        """Open a parametric flood policy with fixed terms. Returns its id.

        "holder" is the holder's wallet address: only that address may
        file the policy's claim. coverage_start / coverage_end are ISO
        dates (YYYY-MM-DD) bounding the covered period.
        """
        if coverage_start > coverage_end:
            raise gl.vm.UserError("coverage_start is after coverage_end")
        self.claim_count = u256(int(self.claim_count) + 1)
        policy_id = "policy-" + str(int(self.claim_count))
        policy = {
            "id": policy_id,
            "holder": holder,
            "location": location,
            "threshold_mm": int(threshold_mm),
            "payout_amount": int(payout_amount),
            "asset": asset,
            "coverage_start": coverage_start,
            "coverage_end": coverage_end,
            "status": "ACTIVE",
        }
        self._save_claim(policy_id, policy)
        self._log({"event": "policy_opened", "policy": policy})
        return policy_id

    @gl.public.write
    def file_claim(
        self, policy_id: str, event_date: str, report_url: str
    ) -> str:
        """File a claim against a policy, pointing at the official report.

        Only the policy holder may file. The evidence URL must be an
        official BMKG/BNPB page and the event date must fall inside the
        policy's coverage period; violations revert before any state is
        written, so a policy's single claim slot can never be occupied
        by a stranger or by an unauthenticated claim.
        """
        policy = self._load_claim(policy_id)
        if self._sender() != policy["holder"]:
            raise gl.vm.UserError(
                "Only the policy holder can file a claim for this policy"
            )
        if policy["status"] != "ACTIVE":
            raise gl.vm.UserError(f"Policy {policy_id} is not ACTIVE")
        if not (policy["coverage_start"] <= event_date <= policy["coverage_end"]):
            raise gl.vm.UserError(
                f"Event date {event_date} is outside the coverage period "
                f"{policy['coverage_start']}..{policy['coverage_end']}"
            )
        self._require_official_evidence(report_url)
        claim_id = policy_id + "-claim"
        if self.claims.get(claim_id, "") != "":
            raise gl.vm.UserError(f"Claim already filed for {policy_id}")
        claim = {
            "id": claim_id,
            "policy_id": policy_id,
            "holder": policy["holder"],
            "location": policy["location"],
            "threshold_mm": policy["threshold_mm"],
            "payout_amount": policy["payout_amount"],
            "asset": policy["asset"],
            "coverage_start": policy["coverage_start"],
            "coverage_end": policy["coverage_end"],
            "event_date": event_date,
            "report_url": report_url,
            "filed_by": self._sender(),
            "status": "PENDING",
            "verdict": "",
            "evidence": "",
        }
        self._save_claim(claim_id, claim)
        self._log({"event": "claim_filed", "claim": claim})
        return claim_id

    @gl.public.write
    def verify_claim(self, claim_id: str) -> None:
        """Judge a filed claim against its official report by consensus."""
        claim = self._load_claim(claim_id)
        if claim["status"] != "PENDING":
            raise gl.vm.UserError(f"Claim {claim_id} is not PENDING")
        # Defense in depth: re-authenticate the evidence source at
        # verification time, not only when the claim was filed.
        self._require_official_evidence(claim["report_url"])

        report_url = claim["report_url"]
        location = claim["location"]
        event_date = claim["event_date"]
        threshold = claim["threshold_mm"]
        coverage_start = claim["coverage_start"]
        coverage_end = claim["coverage_end"]

        def leader_fn() -> dict:
            page = gl.nondet.web.render(report_url, mode="text")
            prompt = (
                "You are verifying a parametric flood insurance claim.\n"
                f"Covered location: {location}\n"
                f"Policy coverage period: {coverage_start} to "
                f"{coverage_end}\n"
                f"Claimed flood date: {event_date}\n"
                f"Policy threshold: {threshold} mm of rainfall within "
                "24 hours.\n"
                f"Evidence source (official BMKG/BNPB only): "
                f"{report_url}\n\n"
                "Below is the content fetched from that official "
                "Indonesian disaster / weather source (a BNPB DIBI "
                "report page, or JSON from the BMKG public API, where "
                'each hourly entry carries "tp" = precipitation in mm '
                'and "datetime" = its UTC timestamp).\n\n'
                "From the content, extract exactly three things: "
                "(1) the location the report is about, (2) the event "
                "date its figures belong to, (3) every precipitation "
                "figure for that date.\n\n"
                "Decision rule - apply it mechanically; ALL three "
                "tests must pass:\n"
                "- LOCATION test: the extracted location matches the "
                "covered location above.\n"
                "- DATE test: the extracted event date equals the "
                "claimed flood date, and that date lies inside the "
                "coverage period above.\n"
                "- THRESHOLD test: the precipitation figures for that "
                "date add up to at least the threshold.\n"
                "- APPROVED only if all three tests pass. REJECTED in "
                "every other case.\n"
                "Your verdict MUST agree with the figures you report: "
                "if the total meets the threshold and the location "
                "and date tests pass, the verdict is APPROVED.\n\n"
                "Source content:\n"
                + page[:6000]
                + '\n\nRespond with JSON only: {"verdict": "APPROVED" or '
                '"REJECTED", "evidence": "ONLY the extracted figures, '
                "e.g. 'Rainfall 2026-11-25: 1.7 + 0.4 + 1.1 = 3.2 mm, "
                "threshold 3 mm' - at most 200 characters, no reasoning, "
                'no commentary"}'
            )
            result = gl.nondet.exec_prompt(prompt, response_format="json")
            if result["verdict"] not in ("APPROVED", "REJECTED"):
                raise gl.vm.UserError("Unexpected verdict from leader")
            return result

        def validator_fn(leader_result: gl.vm.Result) -> bool:
            if not isinstance(leader_result, gl.vm.Return):
                return False
            leader_verdict = leader_result.calldata["verdict"]
            own = leader_fn()
            return own["verdict"] == leader_verdict

        verdict_data = gl.vm.run_nondet_unsafe(leader_fn, validator_fn)

        claim["verdict"] = verdict_data["verdict"]
        claim["evidence"] = verdict_data["evidence"]
        claim["status"] = (
            "APPROVED" if verdict_data["verdict"] == "APPROVED" else "REJECTED"
        )
        self._save_claim(claim_id, claim)
        self._log(
            {
                "event": "claim_verified",
                "claim_id": claim_id,
                "verdict": claim["verdict"],
                "evidence": claim["evidence"],
            }
        )

    @gl.public.write
    def record_payout(self, claim_id: str, payout_ref: str) -> None:
        """Record the off-chain payout of an APPROVED claim and close it.

        Only the contract owner may record a payout: nobody else can
        mark a claim PAID, with any reference, ever.
        """
        if self._sender() != str(self.owner):
            raise gl.vm.UserError(
                "Only the contract owner can record a payout"
            )
        claim = self._load_claim(claim_id)
        if claim["status"] != "APPROVED":
            raise gl.vm.UserError(f"Claim {claim_id} is not APPROVED")
        claim["status"] = "PAID"
        claim["payout_ref"] = payout_ref
        self._save_claim(claim_id, claim)
        policy = self._load_claim(claim["policy_id"])
        policy["status"] = "SETTLED"
        self._save_claim(claim["policy_id"], policy)
        self._log(
            {
                "event": "payout_recorded",
                "claim_id": claim_id,
                "payout_ref": payout_ref,
            }
        )

    # ---------- views ----------

    @gl.public.view
    def get_claim(self, claim_id: str) -> dict:
        return self._load_claim(claim_id)

    @gl.public.view
    def get_policy(self, policy_id: str) -> dict:
        return self._load_claim(policy_id)

    @gl.public.view
    def get_history(self) -> list:
        return [json.loads(entry) for entry in self.history]

    @gl.public.view
    def get_config(self) -> dict:
        return {
            "owner": str(self.owner),
            "policies_opened": int(self.claim_count),
            "threshold_source": "BMKG / BNPB official public reports",
            "official_evidence_domains": list(self.OFFICIAL_EVIDENCE_DOMAINS),
            "file_claim_actor": "policy holder only",
            "record_payout_actor": "contract owner only",
            "verdicts": ["APPROVED", "REJECTED"],
        }

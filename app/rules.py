from __future__ import annotations

import hashlib
from dataclasses import dataclass

from app.models import DeterministicDecision, Incident


ROUTING_TABLE = {
    "payment-gateway": "team-payments-core",
    "fraud-checker": "team-risk-platform",
    "refund-processor": "team-reconciliation",
}

ESCALATION_TABLE = {
    "SEV1": "incident-commander + head-of-payments",
    "SEV2": "oncall-lead + service-owner",
    "SEV3": "service-owner",
    "SEV4": "operations-queue",
}

SLA_TABLE_MIN = {
    "SEV1": 5,
    "SEV2": 15,
    "SEV3": 60,
    "SEV4": 240,
}


@dataclass
class RuleScore:
    sev1_points: int = 0
    sev2_points: int = 0
    sev3_points: int = 0
    reasons: list[str] | None = None

    def __post_init__(self) -> None:
        if self.reasons is None:
            self.reasons = []


def make_dedupe_key(incident: Incident) -> str:
    raw = (
        f"{incident.service}|{incident.region}|{incident.metric_name}|"
        f"{round(incident.metric_value, 2)}|{incident.threshold}"
    )
    return hashlib.sha1(raw.encode("utf-8")).hexdigest()[:12]


def classify_severity_rules(incident: Incident) -> tuple[str, float, list[str]]:
    score = RuleScore()

    breach_ratio = incident.metric_value / incident.threshold if incident.threshold else 0.0
    if incident.metric_name == "payment_success_rate":
        breach_ratio = incident.threshold / max(incident.metric_value, 1.0)

    if incident.estimated_failed_payments > 2000:
        score.sev1_points += 2
        score.reasons.append("Высокая оценка потерь транзакций")
    elif incident.estimated_failed_payments > 500:
        score.sev2_points += 2
        score.reasons.append("Средняя оценка потерь транзакций")
    elif incident.estimated_failed_payments > 50:
        score.sev3_points += 1
        score.reasons.append("Ограниченные потери транзакций")

    if incident.error_rate_pct >= 10:
        score.sev1_points += 2
        score.reasons.append("Критический рост error rate")
    elif incident.error_rate_pct >= 4:
        score.sev2_points += 1
        score.reasons.append("Заметный рост error rate")

    if breach_ratio >= 1.4:
        score.sev1_points += 1
        score.reasons.append("Сильное отклонение от порога")
    elif breach_ratio >= 1.15:
        score.sev2_points += 1
        score.reasons.append("Умеренное отклонение от порога")

    if incident.duration_min >= 30:
        score.sev2_points += 1
        score.reasons.append("Длительная деградация")
    elif incident.duration_min >= 10:
        score.sev3_points += 1
        score.reasons.append("Краткосрочная деградация")

    if incident.chargeback_spike_pct >= 3.0:
        score.sev1_points += 1
        score.reasons.append("Риск всплеска chargeback")
    elif incident.chargeback_spike_pct >= 1.0:
        score.sev2_points += 1
        score.reasons.append("Наблюдается рост chargeback")

    if score.sev1_points >= 3:
        severity = "SEV1"
        confidence = 0.92
    elif score.sev2_points >= 3:
        severity = "SEV2"
        confidence = 0.84
    elif score.sev3_points >= 1 or score.sev2_points >= 1:
        severity = "SEV3"
        confidence = 0.72
    else:
        severity = "SEV4"
        confidence = 0.66

    if not score.reasons:
        score.reasons.append("Сработало базовое правило низкого риска")

    return severity, confidence, score.reasons


def route_team(incident: Incident) -> str:
    return ROUTING_TABLE.get(incident.service, "team-platform-ops")


def should_require_human_approval(severity: str, confidence: float) -> bool:
    # Для критических событий или низкой уверенности эскалация только после подтверждения.
    return severity in {"SEV1", "SEV2"} or confidence < 0.75


def deterministic_decision(incident: Incident) -> DeterministicDecision:
    severity, confidence, reasons = classify_severity_rules(incident)
    routed = route_team(incident)
    dedupe_key = make_dedupe_key(incident)

    return DeterministicDecision(
        severity=severity,
        confidence=confidence,
        route_team=routed,
        escalation_team=ESCALATION_TABLE[severity],
        sla_minutes=SLA_TABLE_MIN[severity],
        require_human_approval=should_require_human_approval(severity, confidence),
        reasons=reasons,
        dedupe_key=dedupe_key,
    )

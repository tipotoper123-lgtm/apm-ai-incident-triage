from __future__ import annotations

import json
import os

from pydantic import ValidationError

from app.models import AIEnrichment, DeterministicDecision, Incident

try:
    from openai import OpenAI
except Exception:  # pragma: no cover - для демо допускаем работу без внешнего пакета
    OpenAI = None


SYSTEM_PROMPT = """
Ты AI-помощник для APM TechOps в платежной компании.
Твоя задача: помочь оператору быстро понять инцидент, но НЕ принимать финальные решения автоматически.
Правила:
1) Пиши кратко и по делу.
2) Не придумывай факты вне входных данных.
3) Учитывай риск для платежей, SLA и клиента.
4) Возвращай только JSON строго по схеме.
5) Если данных недостаточно, явно укажи это в probable_root_causes.
""".strip()


def _fallback_enrichment(incident: Incident, decision: DeterministicDecision) -> AIEnrichment:
    summary = (
        f"Инцидент {incident.incident_id}: сервис {incident.service} в регионе {incident.region} "
        f"показывает отклонение метрики {incident.metric_name}. "
        f"Детерминированная оценка: {decision.severity}, маршрут {decision.route_team}."
    )

    probable_causes = [
        "Недавний релиз или изменение конфигурации",
        "Проблема внешнего провайдера/эквайера",
        "Локальная деградация инфраструктуры сервиса",
    ]

    recommendation = (
        f"Подтвердить влияние на платежи, открыть war-room для {decision.severity} "
        f"и уведомить {decision.escalation_team}."
    )
    operator_message = (
        f"[{decision.severity}] Проверить дашборд ошибок, последний деплой и статус внешних интеграций."
    )

    return AIEnrichment(
        summary=summary,
        probable_root_causes=probable_causes,
        escalation_recommendation=recommendation,
        operator_message=operator_message,
        confidence=0.67,
    )


def llm_enrich(incident: Incident, decision: DeterministicDecision) -> AIEnrichment:
    api_key = os.getenv("OPENAI_API_KEY")
    model = os.getenv("LLM_MODEL", "gpt-4.1-mini")
    if not api_key or OpenAI is None:
        return _fallback_enrichment(incident, decision)

    client = OpenAI(api_key=api_key)
    input_payload = {
        "incident": incident.model_dump(),
        "deterministic_decision": decision.model_dump(),
    }

    user_prompt = f"""
Входные данные инцидента:
{json.dumps(input_payload, ensure_ascii=False, indent=2)}

Верни JSON такого вида:
{{
  "summary": "string",
  "probable_root_causes": ["string", "string"],
  "escalation_recommendation": "string",
  "operator_message": "string",
  "confidence": 0.0
}}
""".strip()

    try:
        resp = client.responses.create(
            model=model,
            input=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": user_prompt},
            ],
            temperature=0.2,
        )
        text = resp.output_text.strip()
        data = json.loads(text)
        return AIEnrichment(**data)
    except (json.JSONDecodeError, ValidationError, Exception):
        return _fallback_enrichment(incident, decision)

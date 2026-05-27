# Архитектура демо (кратко)

## Компоненты
1. `Ingestion UI` (Streamlit форма / JSON input).
2. `Deterministic Engine` (правила severity, routing, SLA, dedupe).
3. `AI Copilot` (summary, probable causes, recommendation).
4. `Human Approval` (обязательная точка контроля).
5. `Audit Store` (SQLite журнал решений).

## Поток данных
1. Инцидент поступает в UI.
2. Валидируется через Pydantic.
3. Обрабатывается правилами.
4. Обогащается AI-резюме (или fallback).
5. Оператор подтверждает/отклоняет.
6. Финальное решение пишется в audit log.

## Безопасные решения
1. AI не закрывает инцидент и не меняет severity самостоятельно.
2. SEV1/SEV2 всегда проходят human approval.
3. При сбое LLM система работает в rule-only режиме.

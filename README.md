# AI Incident Triage for APM Payment Operations

Легковесная система AI-поддержки для triage инцидентов в платежных системах: классифицирует критичность, предлагает маршрут эскалации, формирует summary для оператора и ведет аудит решений.

## Какую проблему решает

В платежных операциях инциденты часто приходят шумным потоком (APM, логи, алерты), из-за чего растут:
1. Время первичной диагностики.
2. Ошибки маршрутизации между командами.
3. Риск неправильной или поздней эскалации.

Проект ускоряет triage и снижает операционный риск, при этом сохраняет контроль за человеком (human-in-the-loop).

## Архитектура решения

### 1) Детерминированный rules-engine
1. Валидация входа через Pydantic-модели.
2. Классификация severity на основе правил и бизнес-сигналов.
3. Назначение команды по routing table.
4. Назначение SLA по severity.
5. Дедупликация через fingerprint ключ.

### 2) AI reasoning layer
1. Краткая суммаризация инцидента.
2. Вероятные причины (root-cause hints).
3. Рекомендация по тексту эскалации.
4. Сообщение оператору для первых шагов диагностики.

### 3) Human-in-the-loop approval
1. Подтверждение решения оператором перед эскалацией.
2. Сохранение результата approve/reject в аудит.
3. Fallback на rule-only режим, если LLM недоступна.

## Ключевые возможности

1. Severity classification (`SEV1-SEV3` для высоко/средне/низко-критичных кейсов; также поддерживается `SEV4` как низкий приоритет).
2. Routing инцидента в целевые команды.
3. SLA assignment по матрице критичности.
4. AI incident summarization для on-call оператора.
5. Audit logging всех решений и подтверждений.

## Структура проекта

```text
apm_ai_techops_assignment/
  app/
    ai_agent.py
    rules.py
    models.py
    audit.py
  data/
    sample_incidents.json
  docs/
    architecture.md
    proposal.md
    prompts.md
  streamlit_app.py
  requirements.txt
  README.md
  .gitignore
```

## Установка

1. Клонируйте репозиторий и перейдите в директорию проекта:

```bash
git clone <repo_url>
cd apm_ai_techops_assignment
```

2. Создайте виртуальное окружение:

```bash
python -m venv .venv
```

3. Активируйте окружение:

```bash
.venv\Scripts\activate
```

4. Установите зависимости:

```bash
pip install -r requirements.txt
```

5. Создайте `.env` на основе `.env.example`:

```env
OPENAI_API_KEY=your_openai_api_key
LLM_MODEL=gpt-4.1-mini
SQLITE_PATH=./data/audit.db
```

## Запуск Streamlit-приложения

```bash
streamlit run streamlit_app.py
```

После запуска откройте URL из консоли (обычно `http://localhost:8501`).

## Пример входа

```json
{
  "incident_id": "INC-2026-0001",
  "source_system": "Datadog",
  "service": "payment-gateway",
  "region": "eu-central",
  "metric_name": "payment_success_rate",
  "metric_value": 82.4,
  "threshold": 95.0,
  "duration_min": 18,
  "payment_volume_per_min": 920,
  "estimated_failed_payments": 2920,
  "error_rate_pct": 14.2,
  "chargeback_spike_pct": 1.1,
  "ticket_context": "Резкий рост ошибок 5xx после релиза адаптера Acquirer-X",
  "tags": ["payments", "api", "release"]
}
```

## Ожидаемый результат

1. Присвоенный severity (например, `SEV1`).
2. Назначенная команда (`route_team`) и эскалация (`escalation_team`).
3. SLA-время реакции.
4. AI summary + probable root causes.
5. Запись в аудит после подтверждения оператором.

## Технологии

1. Python
2. Streamlit
3. Pydantic
4. OpenAI API
5. SQLite
6. Pandas

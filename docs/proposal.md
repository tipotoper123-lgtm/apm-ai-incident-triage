# AI-Assisted Incident Ops для APM Tech Ops (практическое предложение)

## 1) Цель и контекст
Цель решения: сократить MTTA/MTTR по платежным инцидентам, уменьшить шум алертов, повысить качество эскалаций и сохранить полный контроль оператора над критичными решениями.

Фокус на реальной эксплуатации:
- AI используется как ускоритель анализа и коммуникаций, а не как автономный «автопилот».
- Критичные действия остаются за детерминированной логикой и человеком.
- Каждый шаг трассируется в аудит-лог с объяснимым выводом.

Ожидаемый операционный эффект за 6-8 недель пилота:
- Снижение MTTA на 25-40%.
- Снижение ручного триажа L2/L3 на 20-30%.
- Рост доли «правильного первого маршрута» на 15-25%.
- Сокращение ложных эскалаций на 10-20%.

## 2) Три AI use case для APM Tech Ops

| Use case | Проблема | Входы | Действие AI | Выход | Пользователь | Операционная ценность | KPI-эффект |
|---|---|---|---|---|---|---|---|
| Интеллектуальный триаж инцидента | Много сигналов, оператор тратит время на первичную интерпретацию | Метрики APM, логи, описание тикета, правила SLA | Суммаризация, выделение контекста, гипотезы причин, оценка уверенности | Короткий actionable summary + приоритетные проверки | L1/L2 on-call | Быстрее «понимание ситуации» и меньше когнитивной нагрузки | MTTA, Time-to-First-Action |
| Рекомендация маршрутизации и эскалации | Инциденты часто уходят «не в ту команду» | Сервис, домен, severity rules, история похожих кейсов | Предложение команды и уровня эскалации с объяснением | Рекомендованный route + эскалационный текст для Slack/Jira | Incident manager, APM operator | Снижение ping-pong между командами | First-Touch Resolution, Reassignment Rate |
| Пост-инцидентное резюме для handoff | Потеря контекста между сменами и командами | Таймлайн событий, решения оператора, метрики влияния | Структурированное резюме, незакрытые риски, next actions | Операторский handoff brief | Смена on-call, менеджер смены | Стабильный handoff и меньше повторной диагностики | MTTR, Handoff Quality Score |

## 3) Детальный дизайн AI-агента (глубокий)

### 3.1 Trigger
1. Входящий alert из Datadog/Prometheus/Grafana webhook.
2. Ручной запуск оператором из панели инцидентов.

### 3.2 Inputs
1. Сигналы: metric_name, value, threshold, duration.
2. Бизнес-влияние: объем платежей, estimated failed payments, chargeback spike.
3. Контекст: последние релизы, статус внешних эквайеров, заметки тикета.
4. Операционные правила: SLA, routing table, escalation matrix, suppress windows.

### 3.3 Интеграции
1. APM/Monitoring: Datadog, Prometheus, Grafana.
2. Ticketing: Jira/ServiceNow (или mock API).
3. Коммуникации: Slack webhook / Teams.
4. Хранилище аудита: SQLite/Postgres.
5. LLM API: OpenAI Responses API.

### 3.4 Decision logic (пошагово)
1. Нормализация входа (schema validation, обязательные поля).
2. Дедупликация (fingerprint по сервису, региону, метрике, уровню отклонения).
3. Правила severity (SEV1-SEV4) на основе impact + duration + error rate + business signals.
4. Детерминированный route team и SLA timer.
5. Запуск AI-слоя только после правил: summary, probable causes, escalation recommendation.
6. Композитная уверенность:
   - `rule_confidence` из правил.
   - `ai_confidence` из модели.
   - `final_confidence = 0.65*rule + 0.35*ai`.
7. Human checkpoint:
   - Всегда для SEV1/SEV2.
   - Для SEV3/SEV4 при `final_confidence < 0.75`.
8. После апрува: отправка в канал эскалации и запись в аудит.

### 3.5 Confidence scoring
| Сигнал | Вес | Обоснование |
|---|---|---|
| Потери транзакций | 0.35 | Прямой денежный риск |
| Error rate / latency breach | 0.25 | Техническая критичность |
| Длительность | 0.15 | Риск эскалации инцидента во времени |
| Chargeback/fraud risk | 0.15 | Отложенный финансовый ущерб |
| AI-согласованность описания | 0.10 | Поддержка оператора, не источник истины |

### 3.6 Severity classification (правила)
1. `SEV1`: высокая потеря платежей, критичный error rate, сильное отклонение SLA.
2. `SEV2`: заметная деградация с подтвержденным бизнес-влиянием.
3. `SEV3`: локальная деградация, ограниченный impact.
4. `SEV4`: низкий риск, мониторинг и отложенная обработка.

### 3.7 Routing logic
1. Табличное соответствие `service -> owning team`.
2. Если сервис неизвестен: `team-platform-ops` + флаг «требуется классификация сервиса».
3. Эскалационный контур выбирается строго по severity matrix.

### 3.8 Escalation rules
1. `SEV1`: instant page incident commander + head of payments, SLA ack 5 минут.
2. `SEV2`: on-call lead + service owner, SLA ack 15 минут.
3. `SEV3`: service owner, SLA ack 60 минут.
4. `SEV4`: очередь operations, SLA ack 240 минут.

### 3.9 Human approval checkpoints
1. Подтверждение перед внешней эскалацией для SEV1/SEV2.
2. Подтверждение для низкой уверенности (`final_confidence < 0.75`).
3. Обязательное поле `approved_by` и комментарий при override.

### 3.10 Guardrails
1. Запрет на автоматическое закрытие инцидента AI-компонентом.
2. Запрет на изменение severity AI-слоем без правила override.
3. Ограничение промпта: только предоставленные факты, без «додумывания».
4. PII-redaction до вызова LLM.
5. Таймаут LLM + fallback к rule-only режиму.

### 3.11 Audit trail
Минимально записываются:
1. incident_id, timestamp, dedupe_key.
2. Правильная классификация severity и причины сработавших правил.
3. AI summary + confidence.
4. Действие оператора (approve/reject/override), кто и когда.
5. Финальный route/escalation и SLA состояние.

### 3.12 Fallback и отказоустойчивость
1. LLM недоступен: только deterministic pipeline + стандартный шаблон summary.
2. Ошибка интеграции Slack/Jira: retry с exponential backoff и DLQ.
3. Невалидные данные: quarantine queue + алерт в ops-канал.
4. Конфликт маршрута: ручной re-route с записью причины override.

### 3.13 Observability и logging
1. Метрики пайплайна: ingestion_rate, dedupe_ratio, ai_latency, approval_rate.
2. SLO агента: 99% событий обработаны < 30 сек (без внешней эскалации).
3. Структурированные логи JSON с correlation_id.
4. Dashboard: MTTA, false escalation, model fallback rate.

### 3.14 Feedback loop
1. Оператор помечает качество рекомендации (`useful/not useful`).
2. Еженедельный разбор mismatch: предложенный route vs фактический.
3. Корректировка rule thresholds и prompt templates.
4. Версионирование prompt/rules с changelog и датой rollout.

## 4) End-to-end workflow: где правила, где AI

| Этап | Детерминированно (обязательно) | AI-компонент (опционально) |
|---|---|---|
| Ingestion | schema validation, дедупликация, suppression windows | нет |
| Severity | пороговые правила, бизнес-impact scoring | мягкая проверка качества описания |
| Routing | routing table, escalation matrix, SLA timer | рекомендация текста эскалации |
| Incident comms | обязательные шаблоны и каналы | краткое summary и handoff brief |
| Approval | mandatory checkpoint для high-risk | подсказка оператору по следующим шагам |
| Audit | immutable запись решения | enrichment-поле для контекста |

Ключевой принцип: AI не заменяет контрольные операции, а снижает время на анализ и коммуникацию.

## 5) Практичный lightweight demo (Streamlit)

Демо реализует:
1. Ингест инцидента из панели или JSON.
2. Детерминированную классификацию severity.
3. AI-суммаризацию и гипотезы причин.
4. Рекомендацию команды маршрутизации и эскалации.
5. Расчет confidence score.
6. Кнопку операторского approve.
7. Audit log панель на SQLite.

Почему это достаточно для assignment:
1. Показывает зрелое разделение ответственности rules vs AI.
2. Демонстрирует безопасность: human-in-the-loop, fallback, auditability.
3. Запускается за 2-4 часа без overengineering.

## 6) Архитектура решения

Логические блоки:
1. `Incident Ingestion Layer` (webhook/input form).
2. `Deterministic Engine` (severity, routing, SLA, dedupe).
3. `AI Copilot Layer` (summary, context extraction, escalation wording).
4. `Human Approval Layer` (approve/reject/override).
5. `Execution Layer` (Slack/Jira simulation).
6. `Audit & Metrics Layer` (SQLite/Postgres + dashboard KPI).

Поток: alert -> validate -> rules -> AI enrich -> operator approval -> escalate -> audit -> feedback.

## 7) Рекомендуемый стек

| Слой | Технологии |
|---|---|
| UI демо | Streamlit |
| API (опционально) | FastAPI |
| Логика | Python + Pydantic |
| LLM | OpenAI Responses API |
| Хранилище аудита | SQLite (demo) / Postgres (prod) |
| Интеграции | Slack webhook, Jira API (или mock) |
| Наблюдаемость | OpenTelemetry + Prometheus/Grafana (prod) |

## 8) KPI framework

| KPI | Формула | Базовая цель |
|---|---|---|
| MTTA | avg(time from alert to first action) | -30% |
| MTTR | avg(time to mitigation) | -20% |
| First-route accuracy | incidents routed right from first attempt | +20% |
| False escalation rate | wrong high-severity escalations / total | -15% |
| AI usefulness score | useful votes / total AI suggestions | >75% |
| Fallback rate | LLM fallback events / total | <10% |

## 9) Риск-анализ и контрмеры

| Риск | Вероятность | Влияние | Контрмера |
|---|---|---|---|
| Галлюцинация AI | Средняя | Высокое | Ограниченный prompt + deterministic truth + approval |
| Ошибочная эскалация | Средняя | Высокое | SEV-guardrails + manual checkpoint |
| Сбой LLM API | Средняя | Среднее | Rule-only fallback, retry, timeout |
| Drift правил | Высокая | Среднее | Еженедельный review, change control |
| Потеря аудита | Низкая | Высокое | write-ahead log, backup, immutable policy |

## 10) Примеры промптов внутри агента

### Prompt: Incident Summary
«Сформируй краткое резюме инцидента для on-call инженера. Используй только факты из входа. Укажи влияние на платежи, вероятные причины и первые 3 шага проверки. Формат: JSON.»

### Prompt: Escalation Recommendation
«На основе severity, маршрута и SLA сформируй сообщение для эскалации в Slack. Не изменяй severity. Если уверенность ниже 0.75, явно укажи необходимость подтверждения оператором.»

### Prompt: Handoff Brief
«Собери handoff-резюме для следующей смены: что известно, что проверено, что остается риском, какие действия запланированы до конца SLA-окна.»

## 11) Улучшения для масштабирования
1. Перейти на event bus (Kafka/NATS) для ingestion и retry-очередей.
2. Добавить feature store исторических инцидентов для более точной кластеризации.
3. Внедрить policy engine (OPA) для централизованных guardrails.
4. Добавить evaluation harness: replay исторических инцидентов до релиза новых правил/промптов.
5. Встроить A/B тестирование prompt versions и routing strategies.

## 12) Резюме
Предложенная архитектура демонстрирует зрелый TechOps-подход: правила управляют риском и SLA, AI сокращает время анализа и повышает качество коммуникаций, а оператор остается финальной контрольной точкой для критичных решений. Это практично для пилота и готово к постепенному масштабированию в production.

from __future__ import annotations

import json
import os
from pathlib import Path

import pandas as pd
import streamlit as st

from app.ai_agent import llm_enrich
from app.audit import init_db, read_recent_audits, write_audit
from app.models import AuditRecord, Incident
from app.rules import deterministic_decision


def load_samples(path: str) -> list[dict]:
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def init_state() -> None:
    if "analysis" not in st.session_state:
        st.session_state.analysis = None


def severity_color(severity: str) -> str:
    return {
        "SEV1": "red",
        "SEV2": "orange",
        "SEV3": "blue",
        "SEV4": "green",
    }.get(severity, "gray")


def main() -> None:
    st.set_page_config(page_title="APM AI Incident Copilot", layout="wide")
    init_state()

    db_path = os.getenv("SQLITE_PATH", "./data/audit.db")
    init_db(db_path)

    st.title("APM AI Incident Copilot (демо)")
    st.caption(
        "Детерминированные правила + AI-помощник + операторское подтверждение + аудит."
    )

    samples = load_samples("./data/sample_incidents.json")

    col_left, col_right = st.columns([1.1, 1.3])

    with col_left:
        st.subheader("1) Ингест инцидента")
        selected = st.selectbox(
            "Выберите тестовый инцидент",
            options=[item["incident_id"] for item in samples],
            index=0,
        )

        base = next(item for item in samples if item["incident_id"] == selected)
        incident_json = st.text_area(
            "JSON инцидента",
            value=json.dumps(base, ensure_ascii=False, indent=2),
            height=380,
        )

        if st.button("Запустить анализ", type="primary"):
            try:
                parsed = json.loads(incident_json)
                incident = Incident(**parsed)
                det = deterministic_decision(incident)
                ai = llm_enrich(incident, det)
                st.session_state.analysis = {
                    "incident": incident.model_dump(),
                    "deterministic": det.model_dump(),
                    "ai": ai.model_dump(),
                }
                st.success("Анализ выполнен")
            except Exception as exc:
                st.error(f"Ошибка парсинга/анализа: {exc}")

    with col_right:
        st.subheader("2) Результат обработки")
        analysis = st.session_state.analysis
        if not analysis:
            st.info("Выберите инцидент и нажмите 'Запустить анализ'.")
        else:
            det = analysis["deterministic"]
            ai = analysis["ai"]
            inc = analysis["incident"]

            st.markdown(
                f"**Severity:** :{severity_color(det['severity'])}[{det['severity']}]  |  "
                f"**Уверенность правил:** {det['confidence']:.2f}  |  "
                f"**Уверенность AI:** {ai['confidence']:.2f}"
            )
            st.markdown(
                f"**Routing team:** `{det['route_team']}`  |  "
                f"**Escalation:** `{det['escalation_team']}`  |  "
                f"**SLA:** `{det['sla_minutes']} мин`"
            )
            st.markdown(f"**Dedupe key:** `{det['dedupe_key']}`")

            st.markdown("**Причины (правила):**")
            for reason in det["reasons"]:
                st.write(f"- {reason}")

            st.markdown("**AI summary:**")
            st.write(ai["summary"])

            st.markdown("**Вероятные причины:**")
            for cause in ai["probable_root_causes"]:
                st.write(f"- {cause}")

            st.markdown("**Рекомендация по эскалации:**")
            st.write(ai["escalation_recommendation"])

            st.markdown("**Сообщение оператору:**")
            st.code(ai["operator_message"], language="text")

            st.divider()
            st.subheader("3) Human approval checkpoint")
            st.write(
                "Критичные или неуверенные решения не отправляются в эскалацию без подтверждения."
            )
            approver = st.text_input("Оператор", value="apm_oncall_user")
            notes = st.text_area("Комментарий оператора", value="")
            approved = st.checkbox("Подтверждаю эскалацию и маршрут", value=False)

            if st.button("Записать в аудит"):
                record = AuditRecord(
                    incident_id=inc["incident_id"],
                    deterministic_decision=det,
                    ai_enrichment=ai,
                    approved=approved,
                    approved_by=approver if approved else "pending",
                    notes=notes,
                )
                write_audit(db_path, record)
                st.success("Запись добавлена в журнал аудита")

    st.divider()
    st.subheader("4) Журнал аудита (последние 20 записей)")
    rows = read_recent_audits(db_path, limit=20)
    if rows:
        df = pd.DataFrame(rows)
        st.dataframe(df, use_container_width=True)
    else:
        st.caption("Журнал пока пуст.")

    with st.expander("Показать технический JSON последнего анализа"):
        st.json(st.session_state.analysis or {})

    docs_dir = Path("./docs").resolve()
    st.caption(f"Документация по архитектуре: {docs_dir}")


if __name__ == "__main__":
    main()

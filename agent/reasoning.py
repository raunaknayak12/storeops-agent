import json
import os
from dataclasses import asdict

from agent.actions import Action, Plan, Price, Restock, Status
from agent.analysis import Report


def candidates(report: Report) -> list[Action]:
    result = []
    for item in report.items:
        p, e = item.product, item.event
        if e and item.loss > 0 and e.after.orders < e.before.orders:
            if e.field == "price" and e.old < e.new == p.price:
                result.append(
                    Price(
                        product_id=p.id,
                        action="price",
                        value=e.old,
                        priority="high",
                        evidence_id=e.id,
                    )
                )
            if e.field == "status" and e.old == "active" and e.new == p.status == "hidden":
                result.append(
                    Status(
                        product_id=p.id,
                        action="status",
                        value="active",
                        priority="high",
                        evidence_id=e.id,
                    )
                )
    result.extend(
        Restock(
            product_id=i.product.id,
            action="restock",
            value=i.quantity,
            evidence_id=f"{i.product.id}.supply",
            priority="medium",
        )
        for i in report.items
        if i.quantity
    )
    return result


def validate(raw, allowed):
    plan = Plan.model_validate_json(raw)
    seen = set()
    for a in plan.actions:
        if a.product_id in seen or not any(
            a.model_copy(update={"priority": b.priority}) == b for b in allowed
        ):
            raise ValueError("duplicate or unsupported proposal")
        seen.add(a.product_id)
    return sorted(plan.actions, key=lambda a: ["high", "medium", "low"].index(a.priority))


def evidence(report, action):
    item = report.lookup(action.product_id)
    p = item.product
    return {
        "proposal": action.model_dump(mode="json"),
        "loss_per_day": item.loss,
        "event": asdict(item.event) if item.event else None,
        "days_left": item.coverage,
        "orders_per_day": item.demand,
        "price": p.price,
        "unit_cost": p.unit_cost,
        "stock": p.stock,
        "status": p.status,
        "supplier_limit": p.supplier_max_restock,
        "open_orders": [o.id for o in item.pending],
    }


def recommend(report, trace, simulate=False):
    allowed = candidates(report)
    facts = {
        "window": asdict(report.window),
        "revenue_change_pct": report.revenue_change,
        "views_change_pct": report.views_change,
        "choices": [evidence(report, a) for a in allowed],
    }
    trace.log("evidence", facts=facts)
    if simulate:
        trace.log("model", provider="simulated")
        return validate(Plan(actions=allowed).model_dump_json(), allowed)
    key = os.getenv("GEMINI_API_KEY", "").strip()
    if not key:
        raise ValueError("no provider key")
    from openai import OpenAI, OpenAIError

    model = os.getenv("STORE_MODEL", "gemini-3.5-flash-lite")
    trace.log("model", provider="Gemini", model=model)
    try:
        with OpenAI(
            api_key=key,
            base_url="https://generativelanguage.googleapis.com/v1beta/openai/",
            timeout=25,
            max_retries=0,
        ) as client:
            response = client.chat.completions.create(
                model=model,
                response_format={"type": "json_object"},
                messages=[
                    {
                        "role": "system",
                        "content": 'You advise a store manager. Assess the evidence for reversals and urgent inventory risk. Select defensible proposals and rank by urgency, magnitude and uncertainty. Return JSON {"actions": [...]} copying the proposal objects exactly except priority (high, medium or low). Select at most one per product. No other fields.',
                    },
                    {"role": "user", "content": json.dumps(facts, default=str)},
                ],
            )
    except OpenAIError as exc:
        raise ValueError(type(exc).__name__) from exc
    trace.log("usage", tokens=response.usage.total_tokens if response.usage else None)
    return validate(response.choices[0].message.content or "", allowed)

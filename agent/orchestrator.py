from dataclasses import asdict

from agent.analysis import analyze
from agent.client import StoreError
from agent.display import proposal, report_view
from agent.execution import Result, execute
from agent.policies import approve, policy
from agent.reasoning import recommend


def decide(store, a, item, dry):
    state, reason = policy(a, item.product, item.pending)
    store.trace.log("policy", proposal=a.model_dump(mode="json"), state=state, reason=reason)
    print(f"Policy {state} - {reason}")
    if state != "eligible":
        return Result(state, reason)
    if dry:
        return Result("skipped", "dry run")
    consent = approve()
    store.trace.log(
        "approval",
        approved=consent,
        proposal=a.model_dump(mode="json"),
        observed=item.product.model_dump(mode="json", exclude={"name", "category"}),
        pending=[o.id for o in item.pending],
    )
    return execute(store, a, item) if consent else Result("declined", "no consent")


def investigate(store, window, simulate, dry, counts):
    trace = store.trace
    try:
        report = analyze(*store.load(), window)
    except (ValueError, StoreError) as exc:
        reason = str(exc) if type(exc) in (ValueError, StoreError) else "invalid store data"
        trace.log("incomplete", reason=reason)
        print(f"Incomplete evidence - {reason}. Writes disabled.")
        return 1
    report_view(report)
    trace.log(
        "analysis",
        before=asdict(report.before),
        after=asdict(report.after),
        losses={i.product.id: i.loss for i in report.items},
    )
    if simulate:
        print("\nUsing simulated recommendations.")
    try:
        actions = recommend(report, trace, simulate)
    except (ValueError, IndexError, TypeError) as exc:
        reason = str(exc) if type(exc) is ValueError else "invalid model output"
        trace.log("analysis_only", reason=reason)
        print(f"Model unavailable or invalid ({reason}) - analysis only. Writes disabled.")
        return 0
    if not actions:
        print("No supported changes recommended.")
    for a in actions:
        item = report.lookup(a.product_id)
        proposal(a, item, window)
        outcome = decide(store, a, item, dry)
        counts[outcome.state] += 1
        trace.log(
            "result", product=a.product_id, action=a.action, expected=a.value, **asdict(outcome)
        )
        print(
            f"{a.product_id} {outcome.state} - {outcome.detail}. Expected {a.value}, observed {outcome.observed if outcome.observed is not None else 'unavailable'}."
        )
    return int(bool(counts["failed"] or counts["unknown"]))

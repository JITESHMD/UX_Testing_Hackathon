"""Rule-based friction detection over the recorded steps."""

from __future__ import annotations

from collections import Counter
from statistics import median

from app.schemas.execution import FrictionEvent, StepRecord

EXCESS_STEP_THRESHOLD = 20
REVISIT_THRESHOLD = 3


class FrictionDetector:
    def detect(self, steps: list[StepRecord], signatures: list[str], *, case_type: str,
               abandoned: bool, step_limit: int = EXCESS_STEP_THRESHOLD) -> list[FrictionEvent]:
        """Adds hesitation, dead-end, excess-step, wrong-path and abandonment events."""
        events: list[FrictionEvent] = []
        if not steps:
            return events
        typical_dwell = median(s.dwell_ms for s in steps)
        visits: Counter[str] = Counter()
        previous_signature = None
        for record, signature in zip(steps, signatures):
            slow = len(steps) >= 4 and typical_dwell > 0 and record.dwell_ms > 2 * typical_dwell
            if record.confusion >= 4 or slow:
                events.append(FrictionEvent(type="hesitation", step=record.step, path=record.path,
                                            element=record.target, detail=record.observation))
            # Count a revisit only when the user LEFT this view and came back to it.
            if signature != previous_signature:
                visits[signature] += 1
                if visits[signature] == REVISIT_THRESHOLD:
                    events.append(FrictionEvent(type="dead_end", step=record.step, path=record.path,
                                                detail="The same view was reached 3 times without progress."))
            previous_signature = signature
            if record.action == "back":
                events.append(FrictionEvent(type="wrong_path", step=record.step, path=record.path,
                                            detail="The persona had to go back."))
        if case_type == "journey" and len(steps) > step_limit:
            events.append(FrictionEvent(type="excess_steps", step=steps[-1].step, path="",
                                        detail=f"The journey took {len(steps)} actions "
                                               f"(this persona's limit is {step_limit})."))
        if abandoned:
            last = steps[-1]
            events.append(FrictionEvent(type="abandonment", step=last.step, path=last.path,
                                        element=last.target, detail=last.observation))
        return events

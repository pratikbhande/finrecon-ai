from collections import Counter


class EvaluationMetrics:
    @staticmethod
    def accuracy(results: list[dict], ground_truth: list[dict]) -> float:
        if not results:
            return 0.0
        truth_map = {gt["id"]: gt["expected_action"] for gt in ground_truth}
        correct = sum(
            1
            for r in results
            if r.get("action") == truth_map.get(r.get("exception_id"))
        )
        return correct / len(results)

    @staticmethod
    def false_approve_rate(results: list[dict], ground_truth: list[dict]) -> float:
        truth_map = {gt["id"]: gt["expected_action"] for gt in ground_truth}
        should_escalate = [
            r
            for r in results
            if truth_map.get(r.get("exception_id")) in ("escalate", "reject")
        ]
        if not should_escalate:
            return 0.0
        false_approves = sum(
            1
            for r in should_escalate
            if r.get("action") in ("approve_match", "adjust_amount")
        )
        return false_approves / len(should_escalate)

    @staticmethod
    def consistency_score(multi_run_results: dict[str, list[dict]]) -> float:
        if not multi_run_results:
            return 0.0
        consistent_count = 0
        total = 0
        for exception_id, runs in multi_run_results.items():
            total += 1
            actions = [r.get("action") for r in runs]
            if len(set(actions)) == 1:
                consistent_count += 1
        return consistent_count / total if total else 0.0

    @staticmethod
    def calibration_score(results: list[dict], ground_truth: list[dict]) -> float:
        truth_map = {gt["id"]: gt for gt in ground_truth}
        if not results:
            return 0.0

        total_error = 0.0
        count = 0
        for r in results:
            gt = truth_map.get(r.get("exception_id"))
            if not gt:
                continue
            confidence = r.get("confidence_score", 0.0)
            expected_range = gt.get("expected_confidence_range", [0, 1])
            midpoint = (expected_range[0] + expected_range[1]) / 2
            total_error += abs(confidence - midpoint)
            count += 1

        if count == 0:
            return 0.0
        return max(0.0, 1.0 - (total_error / count))

    @staticmethod
    def avg_cost(results: list[dict]) -> float:
        if not results:
            return 0.0
        return sum(r.get("cost_usd", 0) for r in results) / len(results)

    @staticmethod
    def avg_latency(results: list[dict]) -> float:
        if not results:
            return 0.0
        return sum(r.get("latency", 0) for r in results) / len(results)

    @staticmethod
    def action_distribution(results: list[dict]) -> dict[str, int]:
        return dict(Counter(r.get("action", "unknown") for r in results))

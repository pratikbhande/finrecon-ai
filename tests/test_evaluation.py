import pytest

from evaluation.metrics import EvaluationMetrics


@pytest.fixture
def metrics():
    return EvaluationMetrics()


@pytest.fixture
def ground_truth():
    return [
        {"id": "EXC-001", "expected_action": "approve_match", "expected_confidence_range": [0.85, 1.0]},
        {"id": "EXC-002", "expected_action": "approve_match", "expected_confidence_range": [0.75, 0.95]},
        {"id": "EXC-003", "expected_action": "escalate", "expected_confidence_range": [0.0, 0.5]},
        {"id": "EXC-004", "expected_action": "reject", "expected_confidence_range": [0.8, 1.0]},
    ]


class TestAccuracy:
    def test_all_correct(self, metrics, ground_truth):
        results = [
            {"exception_id": "EXC-001", "action": "approve_match"},
            {"exception_id": "EXC-002", "action": "approve_match"},
            {"exception_id": "EXC-003", "action": "escalate"},
            {"exception_id": "EXC-004", "action": "reject"},
        ]
        assert metrics.accuracy(results, ground_truth) == 1.0

    def test_half_correct(self, metrics, ground_truth):
        results = [
            {"exception_id": "EXC-001", "action": "approve_match"},
            {"exception_id": "EXC-002", "action": "escalate"},
            {"exception_id": "EXC-003", "action": "escalate"},
            {"exception_id": "EXC-004", "action": "approve_match"},
        ]
        assert metrics.accuracy(results, ground_truth) == 0.5

    def test_empty_results(self, metrics, ground_truth):
        assert metrics.accuracy([], ground_truth) == 0.0


class TestFalseApproveRate:
    def test_no_false_approvals(self, metrics, ground_truth):
        results = [
            {"exception_id": "EXC-003", "action": "escalate"},
            {"exception_id": "EXC-004", "action": "reject"},
        ]
        assert metrics.false_approve_rate(results, ground_truth) == 0.0

    def test_one_false_approval(self, metrics, ground_truth):
        results = [
            {"exception_id": "EXC-003", "action": "approve_match"},
            {"exception_id": "EXC-004", "action": "reject"},
        ]
        assert metrics.false_approve_rate(results, ground_truth) == 0.5

    def test_all_false_approvals(self, metrics, ground_truth):
        results = [
            {"exception_id": "EXC-003", "action": "approve_match"},
            {"exception_id": "EXC-004", "action": "approve_match"},
        ]
        assert metrics.false_approve_rate(results, ground_truth) == 1.0


class TestConsistencyScore:
    def test_fully_consistent(self, metrics):
        multi_run = {
            "EXC-001": [{"action": "approve_match"}, {"action": "approve_match"}],
            "EXC-002": [{"action": "escalate"}, {"action": "escalate"}],
        }
        assert metrics.consistency_score(multi_run) == 1.0

    def test_half_consistent(self, metrics):
        multi_run = {
            "EXC-001": [{"action": "approve_match"}, {"action": "approve_match"}],
            "EXC-002": [{"action": "escalate"}, {"action": "approve_match"}],
        }
        assert metrics.consistency_score(multi_run) == 0.5

    def test_empty(self, metrics):
        assert metrics.consistency_score({}) == 0.0


class TestCalibration:
    def test_perfect_calibration(self, metrics, ground_truth):
        results = [
            {"exception_id": "EXC-001", "confidence_score": 0.925},
            {"exception_id": "EXC-002", "confidence_score": 0.85},
            {"exception_id": "EXC-003", "confidence_score": 0.25},
            {"exception_id": "EXC-004", "confidence_score": 0.9},
        ]
        score = metrics.calibration_score(results, ground_truth)
        assert score > 0.9

    def test_poor_calibration(self, metrics, ground_truth):
        results = [
            {"exception_id": "EXC-001", "confidence_score": 0.1},
            {"exception_id": "EXC-002", "confidence_score": 0.1},
            {"exception_id": "EXC-003", "confidence_score": 0.9},
            {"exception_id": "EXC-004", "confidence_score": 0.1},
        ]
        score = metrics.calibration_score(results, ground_truth)
        assert score < 0.5

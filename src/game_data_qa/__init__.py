"""game_data_qa: a data-validation test framework -- the kind of checks a
data QA/test engineer runs -- applied to a synthetic gaming dataset
(players, currency transactions, leaderboard, item catalog, inventory).

Schema contracts, referential integrity, business rules, balance
reconciliation, and statistical anomaly detection, tied together by
workflow.run_workflow.
"""

from game_data_qa.contracts import RecordContract, ValidationReport

__all__ = ["RecordContract", "ValidationReport"]

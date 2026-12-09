import pandas as pd

from app.main import candidate_insights, profile_frame


def test_profile_counts_rows_columns_and_missing_cells():
    frame = pd.DataFrame({"value": [1, 2, None, 4], "label": ["a", "b", "a", "c"]})
    profile = profile_frame(frame)
    assert profile["row_count"] == 4
    assert profile["column_count"] == 2
    assert profile["missing_cells"] == 1


def test_candidate_insights_are_generated_from_data():
    frame = pd.DataFrame({"revenue": [100, 120, 115, 118, 130, 125, 124, 900], "cost": [60, 70, 68, 71, 72, 74, 75, 500]})
    insights = candidate_insights(frame)
    assert insights
    assert all("title" in insight for insight in insights)

import json
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))
from zones import ChangeFilter, Smoother, count_per_zone, foot_point, point_in_polygon

SQUARE = [[0, 0], [10, 0], [10, 10], [0, 10]]
ZONES = [{"name": "T1", "polygon": SQUARE}, {"name": "T2", "polygon": [[20, 0], [30, 0], [30, 10], [20, 10]]}]


def test_point_in_polygon():
    assert point_in_polygon(5, 5, SQUARE) and not point_in_polygon(15, 5, SQUARE)
    triangle = [[0, 0], [10, 0], [0, 10]]
    assert point_in_polygon(2, 2, triangle) and not point_in_polygon(8, 8, triangle)


def test_foot_point_is_bottom_middle():
    assert foot_point([0, 0, 10, 20]) == (5, 20)


def test_count_per_zone_uses_feet_and_counts_once():
    boxes = [[2, 0, 6, 8], [22, 0, 26, 9], [0, 0, 8, 9], [50, 0, 60, 9]]  # 4e personne hors zones
    assert count_per_zone(boxes, ZONES) == {"T1": 2, "T2": 1}
    overlap = [{"name": "A", "polygon": SQUARE}, {"name": "B", "polygon": SQUARE}]
    assert count_per_zone([[2, 0, 6, 8]], overlap) == {"A": 1, "B": 0}


def test_smoother_removes_flicker():
    s = Smoother(3)
    assert [s.push("T1", v) for v in (2, 2, 0, 2, 2)] == [2, 2, 2, 2, 2]
    assert [s.push("T2", v) for v in (0, 0, 0, 3, 3)] == [0, 0, 0, 0, 3]


def test_change_filter_sends_on_change_or_heartbeat():
    f = ChangeFilter(60)
    assert f.should_send("T1", 2, 0)
    assert not f.should_send("T1", 2, 10)
    assert f.should_send("T1", 3, 11)
    assert f.should_send("T1", 3, 80)  # battement de cœur


def test_preview_drawing_runs_headless():
    import pytest
    np = pytest.importorskip("numpy")
    pytest.importorskip("cv2")
    from vision_agent import draw_preview
    frame = np.zeros((60, 60, 3), dtype="uint8")
    out = draw_preview(frame, ZONES[:1], [[2, 0, 6, 8]], {"T1": 1})
    assert out.shape == frame.shape and out.sum() > 0


def test_example_config_is_valid_json_with_zones():
    cfg = json.load(open(os.path.join(os.path.dirname(__file__), "config.example.json"), encoding="utf-8"))
    assert all(len(z["polygon"]) >= 3 for z in cfg["zones"])
